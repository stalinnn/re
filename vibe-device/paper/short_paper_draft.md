# Contract-Driven Cross-Domain Verification for AI-Assisted Embedded Device Design

**Abstract**

AI-assisted design tools increasingly generate firmware, PCB layouts, and mechanical enclosures for embedded devices. However, cross-domain parameter drift—such as GPIO pin mismatches between firmware and PCB, or mechanical interface misalignment—can lead to assembly failures that are tedious to debug manually. We present a contract-driven approach that uses explicit YAML specifications to generate independent firmware, PCB, and enclosure contracts, then validates cross-domain consistency by **re-parsing authoritative tool-native artifacts** (KiCad PCB files, firmware headers) rather than trusting intermediate cached outputs. We evaluate our method on a voice-controlled lamp with 36 cross-domain mutations (12 types × 3 variants) across four ablation baselines. Our complete method achieves 100% detection rate, while cache-only validation detects only 66.7% (+33.3% re-parsing gain). A second device case (temperature/humidity display with I2C topology) demonstrates contract schema reusability across different sensor/actuator combinations. The system provides reproducible end-to-end verification in ~15 seconds with zero false positives across 30 repeated runs.

---

## 1. Introduction

Embedded device design requires coordinated specification of firmware (GPIO assignments, sampling rates), electrical circuits (component selection, net routing), PCB layout (board dimensions, connector placement), and mechanical enclosures (cutout positions, mounting holes). Traditionally, engineers manually cross-check these domains using datasheets, spreadsheets, and visual inspection—a process prone to human error as design complexity scales.