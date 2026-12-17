# Local measurements

Windows laptop, 12 logical threads, 31.78 GiB RAM. Initial free capacity in GiB was C 35.93, D 34.41 and E 241.92. After isolated installs C had 34.25 GiB free. The user’s original storage was left in place.

- Quadro T2000 Max-Q, 4096 MiB. A hardware snapshot showed 108 MiB in use and 13.35 GiB available system RAM. These are point samples, not peak render or model memory.
- A real H.264 NVENC attempt reported required encoder API 13.1, available 13.0. Lightweight, Balanced and Quality all selected libx264 after the capability fix. No driver changes. Complete profile-by-profile benchmarks pending.
- A four-second 1080p24 synthetic CPU encode with four threads took 2.66 s. Peak sampled encoder RSS 412 MiB. Mean whole-machine CPU 58.8% during that probe.
- Browser test initial health 3.01 s, restart 3.68 s. End-to-end production and extraction test took 29.80 s. First-pass renders with CPU fallback took 23.15 s for Memory, 17.18 s for Beacon and 11.60 s for Short. These exclude the later caption remux.
- English Edge voice steps took 6.43 and 7.52 s. The Egyptian Shakir full script failed after retries. Salma succeeded in a separate generation and was imported and normalized. Full voice time unavailable.
- No model inference, authorized analytics sync, peak VRAM or electricity measurement. No large weights installed.
