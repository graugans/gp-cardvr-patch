# User guide

LaTeX sources of the user guide for the Bauhn Vintage Digital Camera
CWS 100, in English (`manual-en.tex`) and German (`manual-de.tex`), with
the shared layout in `style.tex`. A5 portrait, six pages each.

```sh
make            # build/cws100-guide-en.pdf, build/cws100-guide-de.pdf
make VERSION=v1.0.0
```

Needs TeX Live with `qrcode`, `needspace`, `titlesec`, `fancyhdr` and
`latexmk`. The version in the footer comes from `git describe --tags`.

## Release

1. Tag `main` as `vX.Y.Z` (upstream); the mirror carries the tag to GitHub.
2. Build from the tag: `git checkout vX.Y.Z && make -C manual clean all`.
3. Attach both PDFs to the GitHub release of that tag.

Keep both languages in step: a change in one file belongs in the other.
