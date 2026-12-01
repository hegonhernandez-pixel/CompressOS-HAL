# CompressOS Hybrid Runtime USB

Experimental sibling module, inherited from exp/volatile-memory-shader-pipeline. No changes to installed Linux or existing HAL modules.

Goal: boot x86-64 UEFI from USB, copy verified runtime into RAM, start a minimal terminal and eventually run Qwen using CPU and AMD RDNA2 GPU concurrently. Buildroot is the initial candidate; Puppy/SliTaz are alternatives. No desktop/X required for initial console.

Status: design scaffold only; no bootable image or inference implementation yet.

See WORKPLAN.md and profiles/rdna2.json. The model, firmware and driver size are separate from the small loader. No claim of a few-MB complete GPU image.

Safety: internal disks untouched; no automatic swap activation, mounting, installation or firmware changes. Optional swap only on explicitly authorized device. Network optional; signed or pinned model manifest, no secrets in image.
