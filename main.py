"""Sandbox entry: copy the bind file to the output folder."""
import os, shutil, sys

def run():
    local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
    source = "/bot/PREDICTED.json" if os.path.exists("/bot/PREDICTED.json") else local
    folder = "/output" if os.path.isdir("/output") else os.path.join(os.getcwd(), "output")
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, "PREDICTED.json")
    shutil.copyfile(source, target)
    return 0

if __name__ == "__main__":
    sys.exit(run())
