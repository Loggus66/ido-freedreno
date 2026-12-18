# Android integration overlay

Place new files at their final AOSP-relative paths, for example a new init script or service configuration. Do not copy entire pristine files here merely to make a small edit; use `patches/aosp/` for those changes.

This overlay is not a buildable Android tree and is not applied automatically. The final `evidence/DEVICE-TEST-PLAN.md` must tell the full-tree integrator where to copy every file and how to avoid duplicate EGL, gralloc, allocator, and composer implementations.
