import sys, os
from datetime import *
class kitChecker:
  def __init__(self,m,t):
    self.m=m # modules
    self.t=t
  def Check(self,l):
    # check
    r=[]
    for x in l:
        if x not in self.m: r.append(x)
    if self.t>45: print("HOT!!!")
    if r==[]: return True
    else: return False
def calc(a,b):
    try:
        return a/b*100
    except:
        return None
def f(d):
    if d!=None and d.get("temperature")!=None and d.get("temperature")>45 and d.get("kit")!=None: return "alarm for kit "+str(d.get("kit"))+" temp "+str(d.get("temperature"))
    return ""
