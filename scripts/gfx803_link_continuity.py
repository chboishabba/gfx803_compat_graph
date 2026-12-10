"""Identity check for the already compiled objects across native linkage."""


def require_object_continuity(before, after):
    """Reject missing or changed prior objects; allow additional link artifacts.

    A rebuild can be legitimate, but it is not a continuation of the recorded
    object build. It needs a fresh object receipt rather than a replacement
    of the previous evidence.
    """
    if not before:
        raise ValueError("missing pre-link object inventory")
    missing = sorted(before.keys() - after.keys())
    changed = sorted(k for k in before.keys() & after.keys()
                     if before[k] != after[k])
    if missing or changed:
        raise RuntimeError("object identity changed during linkage: "
                           + repr({"missing": missing, "changed": changed}))
