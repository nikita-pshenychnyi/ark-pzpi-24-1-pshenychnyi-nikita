def process(kit, scanned, t):
    # kit = {"code": ..., "modules": [{"uid": ..., "status": ...}]}
    res = {"kit": kit["code"]}
    lst = []
    for m in kit["modules"]:
        if m["status"] != "lost":
            if m["uid"] not in scanned:
                lst.append(m["uid"])
    res["missing"] = lst
    n = 0
    for m in kit["modules"]:
        if m["status"] != "lost":
            n = n + 1
    if n > 0:
        res["percent"] = round((n - len(lst)) / n * 100, 1)
    else:
        res["percent"] = 100.0
    if len(lst) == 0 and t <= 45 and t >= -20:
        res["status"] = "ready"
    elif len(lst) > 0:
        res["status"] = "incomplete"
    else:
        res["status"] = "service"
    return res
