#!/bin/bash/python3

import os
import sys
import random

k = int(sys.argv[1])

random.seed(10)

centroids = os.popen(f"/opt/hadoop/bin/hdfs dfs -cat /preprocess/part-*").read().split("\n")

for c in random.choices(centroids, k=k):
    print(c.strip().split("\t")[1])
