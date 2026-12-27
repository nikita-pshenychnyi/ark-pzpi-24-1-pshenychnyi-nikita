"""Management of the server TLS certificate (Lab 5): creation, inspection, renewal."""
import ipaddress
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

RENEW_WARNING_DAYS = 30
DEFAULT_VALIDITY_DAYS = 365


class CertificateError(Exception):
    """Raised when the certificate is not configured or cannot be read."""


def certificate_paths() -> tuple[Path, Path]:
    """Certificate and key files configured by the deployment (.env)."""
    cert = os.getenv("FIELDKIT_TLS_CERT")
    key = os.getenv("FIELDKIT_TLS_KEY")
    if not cert or not key:
        raise CertificateError("TLS certificate is not configured")
    return Path(cert), Path(key)


def generate_self_signed(cert_path: Path, key_path: Path, hosts: list[str],
                         days: int = DEFAULT_VALIDITY_DAYS) -> None:
    """Create an RSA key and a self-signed certificate for the given host names and IPs."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hosts[0]),
                      x509.NameAttribute(NameOID.ORGANIZATION_NAME, "FieldKit Return")])
    alt_names = []
    for host in hosts:
        try:
            alt_names.append(x509.IPAddress(ipaddress.ip_address(host)))
        except ValueError:
            alt_names.append(x509.DNSName(host))
    now = datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=days))
        .add_extension(x509.SubjectAlternativeName(alt_names), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    cert_path.parent.mkdir(parents=True, exist_ok=True)
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                                           serialization.PrivateFormat.TraditionalOpenSSL,
                                           serialization.NoEncryption()))
    cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))


def certificate_info(cert_path: Path) -> dict:
    """Subject, host names, validity period and fingerprint of a certificate."""
    try:
        certificate = x509.load_pem_x509_certificate(cert_path.read_bytes())
    except (OSError, ValueError) as error:
        raise CertificateError(f"cannot read certificate: {error}") from error
    days_left = (certificate.not_valid_after_utc - datetime.now(timezone.utc)).days
    try:
        alt_names = certificate.extensions.get_extension_for_class(
            x509.SubjectAlternativeName).value
        hosts = [str(value) for value in alt_names.get_values_for_type(x509.DNSName)]
        hosts += [str(value) for value in alt_names.get_values_for_type(x509.IPAddress)]
    except x509.ExtensionNotFound:
        hosts = []
    return {
        "subject": certificate.subject.rfc4514_string(),
        "hosts": hosts,
        "not_before": certificate.not_valid_before_utc.isoformat(),
        "not_after": certificate.not_valid_after_utc.isoformat(),
        "days_left": days_left,
        "renewal_recommended": days_left < RENEW_WARNING_DAYS,
        "sha256": certificate.fingerprint(hashes.SHA256()).hex(":"),
    }


def renew_certificate(days: int) -> dict:
    """Issue a new certificate for the same hosts; the server must be restarted to use it."""
    cert_path, key_path = certificate_paths()
    hosts = certificate_info(cert_path)["hosts"] or ["localhost"]
    generate_self_signed(cert_path, key_path, hosts, days)
    return {**certificate_info(cert_path), "restart_required": True}
