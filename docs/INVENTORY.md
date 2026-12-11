# Source and original work inventory

Pulse Flight uses newly written rules, artwork, tools, tests and descriptions. It does not distribute recordings, code, executables, characters, fonts, or artwork of Flappy Bird. The original visual assets are procedural Canvas paths, gradients, stars and planet bands in `web/view.js`. The layout is local HTML and CSS using platform system fonts. The status mark is CSS.

| Component | Version or interface | Purpose and limits |
| --- | --- | --- |
| C compiler and libc | C17 and POSIX.1-2008; release build records compiler version | Native dynamics, clipping, stdin-free runner, file I/O and clocks |
| Browser | Canvas 2D, File API, Pointer Events, Blob URLs and animation frame callbacks | Offline rendering and local replay I/O; Chromium behavior tested |
| Python | 3.11+ standard library | Study, replay, proof, manifests, archive and watchdog tools; no packages installed |
| Node.js | 22+ with native fetch and WebSocket | Model parity tests and Chrome DevTools Protocol test harness; no npm packages |
| Graphviz | Graphviz `dot`, version printed by `make docs` | Renders editable architecture diagrams; no Graphviz runtime linked |
| GitHub Actions | First-party checkout v6, upload-artifact v6, download-artifact v7, pinned to full commits | Hosted builds and prerelease upload, using standard public runners |
| GitHub CLI and Git | Platform-provided CLI and Git | Tag, source identity, and publication |

Graphviz is distributed under EPL-1.0, Node.js under its bundled license terms including MIT, Python under its PSF license, and Git under GPL-2.0. These development tools are external dependencies. Release archives contain the original Pulse Flight code, browser assets, build outputs, evidence, and documentation. System libraries are dynamically resolved by the native build. No additional project-wide license is declared in this preview.

The creator FAQ, later Epic listing, and background references are linked in [target coverage](TARGETS.md) and [domain mechanics](DOMAIN.md). Links are provided for provenance. Their media and text are absent from release assets.
