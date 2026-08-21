# Contract-Driven Cross-Domain Verification for AI-Assisted Embedded Device Design

**Abstract**

AI-assisted design tools increasingly generate firmware, PCB layouts, and mechanical enclosures for embedded devices. However, cross-domain parameter drift—such as GPIO pin mismatches between firmware and PCB, or mechanical interface misalignment—can lead to assembly failures that are tedious to debug manually. We present a contract-driven approach that uses explicit YAML specifications to generate independent firmware, PCB, and enclosure contracts, then validates cross-domain consistency by **re-parsing authoritative tool-native artifacts** (KiCad PCB files, firmware headers) rather than trusting intermediate cached outputs. We evaluate the approach on two devices with different topologies (a voice-controlled lamp with a PWM output chain, and a temperature/humidity display with a shared I2C bus), using 36 and 27 injected cross-domain defects respectively across four ablation baselines.

Our central methodological finding is negative and concerns validator trustworthiness. In-memory defect injection—the standard convenience in mutation harnesses—cannot observe **oracle circularity**, where an extractor reports the specified value instead of the value present in the artifact. Our own geometry extractor exhibited exactly this defect: with a board outline widened to 61 mm on disk against a 60 mm specification, it reported 60 mm, making the drift structurally invisible to any comparison. We therefore re-evaluate with a disk-injection harness that mutates the artifact files themselves and re-runs validation from disk in a separate process. Under this stricter protocol, re-parsing authoritative artifacts detects 5/5 injected defects while consuming a stale cached geometry JSON detects 3/5, isolating a re-parsing gain of +2/5 that is attributable to observation rather than to harness construction. Both figures were previously overstated by an in-memory ablation that simulated staleness by substituting a clean copy.

We report what the approach cannot cover: pin-function transposition, electrical and timing violations, component authenticity, three-dimensional assembly interference, and thermal behaviour. No physical device was manufactured; all claims concern design artifacts.

---

## 1. Introduction

Embedded device design requires coordinated specification of firmware (GPIO assignments, sampling rates), electrical circuits (component selection, net routing), PCB layout (board dimensions, connector placement), and mechanical enclosures (cutout positions, mounting holes). Traditionally, engineers manually cross-check these domains using datasheets, spreadsheets, and visual inspection—a process prone to human error as design complexity scales.