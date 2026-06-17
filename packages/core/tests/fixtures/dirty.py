"""A deliberately messy Python file: formatting issues and lint violations."""
import os
import sys
import os  # duplicate import

x=1
y =2
z= x+y

def foo( a,b ):
    return a+b

class myClass:
    def __init__(self,x):
        self.x=x
    def getValue( self ):
        return self.x

def bar():
    try:
        pass
    except:       # bare except
        pass

    f = open("file.txt")   # no context manager
    print(f.read())
