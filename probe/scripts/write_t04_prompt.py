#!/usr/bin/env python3
"""Write the t04 prompt to /tmp/t04_prompt.txt (probe helper)."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "probe", "scripts"))
sys.path.insert(0, "/home/hatch/workspace/servediff/probe/scripts")
import gen

corpus = json.load(open("/home/hatch/workspace/servediff/probe/prompts.json"))
item = [p for p in corpus["prompts"] if p["id"] == "t04"][0]
prompt = gen.build_prompt(item, corpus["systems"])
open("/tmp/t04_prompt.txt", "w").write(prompt)
print("wrote", len(prompt), "chars")
