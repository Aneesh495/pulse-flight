# Architecture

Pulse Flight has a browser runtime, a native runtime and an independently written Python rules model. The editable diagrams describe the current preview. Dashed edges carry evidence or state to a check.

## Runtime responsibilities

![Runtime responsibilities](figures/01-system.svg)

[Editable DOT source](figures/01-system.dot)

## Tick ordering

![Tick ordering](figures/02-tick.svg)

[Editable DOT source](figures/02-tick.dot)

## Independent swept contact

![Independent swept contact](figures/03-sweep.svg)

[Editable DOT source](figures/03-sweep.dot)

## Streaming chunk construction

![Streaming chunk construction](figures/04-course.svg)

[Editable DOT source](figures/04-course.dot)

## Rendered observation chain

![Rendered observation chain](figures/05-observation.svg)

[Editable DOT source](figures/05-observation.dot)

## Robust continuation proof

![Robust continuation proof](figures/06-closure.svg)

[Editable DOT source](figures/06-closure.dot)

## Revealed course dynamic programming

![Revealed course dynamic programming](figures/07-tactics.svg)

[Editable DOT source](figures/07-tactics.dot)

## Paced execution evidence

![Paced execution evidence](figures/08-clock.svg)

[Editable DOT source](figures/08-clock.dot)

## Independent archive verification

![Independent archive verification](figures/09-replay.svg)

[Editable DOT source](figures/09-replay.dot)

## Browser session lifecycle

![Browser session lifecycle](figures/10-interface.svg)

[Editable DOT source](figures/10-interface.dot)

## Preview publication

![Preview publication](figures/11-release.svg)

[Editable DOT source](figures/11-release.dot)

## Target identity boundary

![Target identity boundary](figures/12-targets.svg)

[Editable DOT source](figures/12-targets.dot)

The implementation decisions and consequences are recorded in the [architecture decisions](DECISIONS.md).
