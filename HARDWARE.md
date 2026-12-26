# Single-hart hardware boot

On 26 December 2026, a fresh build of [041c331](https://github.com/sirmick/ypcb-riscv-linux/tree/041c331eb9e4b9f62542ab34c92cc12b8be5debb)
booted Linux 6.12.0 to Bash on the XC7K480T-2. One board, one placement
and two volatile JTAG loads. No flash write, guest disk or guest network.
The host used an isolated, translated IOMMU group and vfio-pci for the
10ee:0485 endpoint. The link negotiated 2.5 GT/s x1. The host logged
surprise removal during reconfiguration and successful recovery.

## Reproduce

Follow the [build and boot guide](README.md). We used the revisions in
[sources.lock](sources.lock), eight build threads for the FPGA, Yosys 0.69
and nextpnr c68c1358 with the board patches. Synthesis took 139 seconds,
place and route 2,528 seconds and frame generation 99 seconds on the
builder. The router finished with zero overused wires after 22 passes.
Five long searches on the PCIe MMCM lock signal did complete.

The original flow targets 50 MHz globally. Compare each reported final
frequency to its actual clock. Those reports do not establish hold margin
or certify serial I/O timing.

| Clock | Operating MHz | Reported maximum MHz |
|---|---:|---:|
| SoC | 50 | 62.55 |
| DDR controller | 83.33 | 132.05 |
| DDR reference | 200 | 522.47 |
| PCIe user | 62.5 | 195.50 |
| PIPE | 125 | 322.48 |

## Observations

The board reset pull-up and staged file hashes were checked before load.
INIT and DONE stayed high after five seconds. USER1 reported a 49.97 MHz
SoC clock, calibration state 23, RAM ready and guest reset asserted.
The host checked firmware and kernel readback before releasing the CPU.
The kernel warned that it could not open an initial console. The init
script mounts devtmpfs and reopens /dev/console. Console excerpts follow.

```text
OpenSBI v1.6
Platform HART Count         : 1
Boot HART Base ISA          : rv64imafdc
[   14.019682] Run /init as init process
S5: Linux 6.12.0 on the YPCB-00338-1P1 card, 1 hart(s)
```

The console returned the following results for the three guest commands
(line editing and the host's exit marker omitted).

```text
root@card:~# uname -r && grep -c ^processor /proc/cpuinfo && memtest 64 1
6.12.0
1
memtest: pass 0, 64 MiB: write 7.3 MB/s, read+check 6.0 MB/s, 0 errors so far
memtest: PASS (0 errors)
```

The rates include CPU pattern generation and checking. This tests 64 MiB
of guest allocations, a subset of channel A.

## Repeat on the same card

A second volatile load of the same image completed calibration at state 23,
with a 49.96 MHz SoC clock. The backend verified the same firmware and
kernel before releasing reset. Linux started init at 14.096 seconds,
reported one processor and reached Bash again.

```text
root@card:~# memtest 1536 1
memtest: pass 0, 1536 MiB: write 7.3 MB/s, read+check 6.0 MB/s, 0 errors so far
memtest: PASS (0 errors)
```

That covers a 1.5 GiB guest allocation in one pass. Both loads used the
same placement and a single specimen. Neither was a cold boot.

## SHA256 of the tested files

These identify the particular run. Build timestamps can change hashes.

```text
1008c5191eeb34fe33041c9b36901cb593c52516f5747c3e69fe8863e035a409  soc_s5.bit
37fbbc23255154ffeb42418d91a8107ef13d2842fb319120796a952ba99087aa  fw_jump.bin
0a69780c754035b76eae38ef668930aa60930cb30455c663c120025366ae4fda  Image
18231b75cee9f804dffe976bf412b2073d3b5013cc5b4569eb1040667d5ff578  cardd
```
