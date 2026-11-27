#!/usr/bin/env python3
"""Convert ASCII STL files (OpenSCAD 2021 output) to binary STL in place."""
import struct, sys

def convert(path):
    with open(path, 'rb') as f:
        head = f.read(5)
    if head != b'solid':
        return
    tris, normal, verts = [], None, []
    with open(path) as f:
        for line in f:
            p = line.split()
            if not p:
                continue
            if p[0] == 'facet':
                normal = tuple(float(x) for x in p[2:5]); verts = []
            elif p[0] == 'vertex':
                verts.append(tuple(float(x) for x in p[1:4]))
            elif p[0] == 'endfacet':
                tris.append((normal, verts))
    with open(path, 'wb') as f:
        f.write(b'binary STL, printable-cable-gland'.ljust(80, b' '))
        f.write(struct.pack('<I', len(tris)))
        for n, v in tris:
            f.write(struct.pack('<12fH', *n, *v[0], *v[1], *v[2], 0))

for p in sys.argv[1:]:
    convert(p)
