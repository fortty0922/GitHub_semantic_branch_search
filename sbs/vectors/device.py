import logging

log = logging.getLogger("sbs")


def resolve(name: str) -> str:
    """`auto` picks CUDA when torch sees a GPU, otherwise the CPU; any other value is used as is."""
    import torch

    device = ("cuda" if torch.cuda.is_available() else "cpu") if name == "auto" else name
    log.info("vectors: encoding on %s", device)
    return device
