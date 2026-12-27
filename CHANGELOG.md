# Changelog

This project follows [Semantic Versioning](https://semver.org/).

## Unreleased

Three rules now match what the Studio Importer does:

- RBX101 (too many triangles) is a warning: Studio imports the mesh and reduces it when rendering. If your CI relies on
  this limit, set `"RBX101": "error"` in the configuration.
- RBX301 (several animations) is a warning: the Importer lists every animation of the file.
- In a GLB, RBX101 counts triangles per primitive and RBX103 no longer applies, because Studio makes one MeshPart per
  primitive.

## 0.1.0

First version:

- readers for binary FBX, GLB, PNG, JPEG, TGA and BMP;
- 13 rules based on the Roblox model and texture specifications;
- text, JSON, GitHub annotation and SARIF reports;
- a GitHub Action and a pre-commit hook.
