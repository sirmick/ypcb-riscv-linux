# Linux on a YPCB-00338-1P1

Boot a single 50 MHz VexiiRiscv RV64IMAFDC hart with Sv39, OpenSBI 1.6,
Linux 6.12 and a BusyBox/Bash initramfs. UberDDR3 drives 2 GiB on channel A
(DDR3-667, eight data lanes, CK +60°). A PCIe x1 endpoint carries the boot
images and console. The host backend checks each image by reading it back
before releasing the core. The guest uses a RAM filesystem and starts a root
shell. Use a trusted, isolated lab machine.

This is a focused extraction of the public [S5 design at 11197b9](https://github.com/sirmick/ypcb-00338-1p1/tree/11197b99cc3acaacc1a4b536f37bd284e2550816).
That project's [board log](https://github.com/sirmick/ypcb-00338-1p1/blob/11197b99cc3acaacc1a4b536f37bd284e2550816/board/ypcb-00338-1p1/LOG.md)
records Linux reaching a shell and a 1.5 GiB memory check. For this extraction
we rebuilt the guest software and RTL, checked the top with Yosys, and booted
the kernel to Bash with a 16 MiB memory test on QEMU virt. **[Hardware boot verified](HARDWARE.md)** on a YPCB-00338-1P1.
Two volatile loads of the same image reached Bash and passed guest memory
tests of 64 MiB and 1.5 GiB respectively.

### Which DDR3 rate should I use?

Keep **667 MT/s** for this Linux image. The board project's
[800 and 1066 experiments](https://github.com/sirmick/ypcb-00338-1p1/blob/main/CONTROLS.md#seven-beat-experiment)
use a different UberDDR3 revision, clock setup and training fallback.
Those runs exercised a standalone memory self-test on an SK hynix card.
Here the SoC also takes its 50 MHz clock from the DDR PLL. Changing
only the DDR rate would leave the CPU clock and boot path unverified.
The [tested configuration and hashes](HARDWARE.md) remain unchanged.

## Build the software first

Use Linux with Git, Bash, curl, Python 3, Make, GCC, device-tree-compiler,
gcc-riscv64-linux-gnu and libc6-dev-riscv64-cross, dpkg-deb, flex, bison,
bc, libssl-dev, libelf-dev, and Rust with Cargo. Install JDK 21 and sbt
for RTL, plus Verilator for simulation. Use a checkout path without spaces.
The [lock file](sources.lock) fixes the external sources. The two Debian
packages are checked against SHA256 before unpacking. Set SOURCES to an
absolute directory containing the four pinned checkouts to reuse them.

```sh
./run fetch
./run verify
JOBS=8 ./run guest
qemu-system-riscv64 -machine virt -smp 1 -m 2G -nographic -no-reboot \
  -nic none -kernel build/Image -append 'console=ttyS0 earlycon=sbi rdinit=/init'
```

At the prompt run `memtest 16 1` and `poweroff -f`. QEMU supplies its own
firmware and device tree. The card uses build/fw_jump.bin with its own
embedded device tree. Both use build/Image. The host program is
cardd/target/release/cardd.

## Build the FPGA

Use the [board setup guide](https://github.com/sirmick/ypcb-00338-1p1/blob/11197b99cc3acaacc1a4b536f37bd284e2550816/GETTING-STARTED.md)
with [openXC7 installer 0cb3156](https://github.com/openXC7/toolchain-installer/tree/0cb31563418a2cfec44d68d7d0836e000d73fba6)
at ~/opt/openxc7. Use a fresh dedicated nextpnr checkout. The included
script applies patches 0001–0003 to c68c1358. Keep the default tool paths,
put sbt on PATH and run these commands at the repository root.

```sh
./run rtl
./run test
tools/build-nextpnr.sh
THREADS=8 ./run bit
```

RTL generation writes build/rtl. The bit build regenerates the design in
designs/soc-s5/build and produces soc_s5.bit. Check the reported clocks.
Never drive AC24 low. Keep the board pull-up. Use forced airflow.

## Boot on hardware

Use a dedicated Linux host with an IOMMU and VFIO. Stop any previous user
of the card. Confirm the exact BDF and its IOMMU group before loading or
binding anything. Use the board project's [volatile loading instructions](https://github.com/sirmick/ypcb-00338-1p1/blob/11197b99cc3acaacc1a4b536f37bd284e2550816/tools/jtag.md).
Remove only the idle old endpoint before reconfiguration, then rescan the
bus. No flash or OTP programming is required. Confirm the new endpoint
is 10ee:0485 and bind it to vfio-pci in an isolated group. Do not use
no-IOMMU mode. With xsdb on PATH, check the board before starting cardd.

```sh
python3 designs/soc-s5/check.py --preflight
```

Both USER1 samples must identify S5, show PCIe up and out of reset,
PLL locked, calibration complete at state 23, RAM ready and the guest
still held in reset. The SoC counter must advance. If calibration is
still running, wait and repeat. If the guest has already started, use
`check.py` without the flag for diagnostics. Preflight cannot verify
host isolation or test stored data.

On the card host, replace the example BDF with the verified address. If
building elsewhere, copy the host binary, firmware and kernel to the
corresponding paths first. Loading overwrites guest RAM.

```sh
sudo cardd/target/release/cardd boot 0000:04:00.0 build/fw_jump.bin build/Image
# In a second terminal
sudo cardd/target/release/cardd console
```

Use Ctrl-] then q to detach. Ctrl-] then r resets the guest and loses
RAM filesystem changes. Stop the foreground backend with Ctrl-C after use.

## Verify memory in the guest

At the guest shell run `memtest 64 1` first. On a fresh system with
sufficient free memory, `memtest 1536 1` repeats the larger allocation
used in the [hardware report](HARDWARE.md). Expect `PASS (0 errors)`.
These are CPU tests of allocated guest pages. Their rates include
pattern generation and verification. They do not measure raw DDR
bandwidth. Run the preflight unit tests without hardware using
`python3 -B -m unittest discover -s designs/soc-s5`.

## Attribution

Original project code is [MIT](LICENSE). The [PCIe wrapper](designs/pcie-x1/LICENSE.pcie_7x)
is from regymm/pcie_7x under CERN-OHL-P-2.0. Board constraints are from
[TiferKing](board/ypcb-00338-1p1/LICENSE). External sources retain their
own licenses. UberDDR3 is GPL-3.0 and is copied at build time. This repo
distributes source and build recipes only.
