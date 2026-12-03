"""Verify one actual CUDA computation inside the existing GpuQueue worker."""
import json
import platform

import torch


def main() -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("PyTorch CUDA is unavailable in this job's Python environment")
    x = torch.arange(1024, dtype=torch.float32, device="cuda")
    result = (x * x).sum()
    torch.cuda.synchronize()
    expected = 1023 * 1024 * 2047 / 6  # sum of k^2 for k=0..1023
    if not torch.isclose(result, torch.tensor(expected, device="cuda"), rtol=1e-6):
        raise AssertionError("unexpected CUDA result")
    print(json.dumps({"python": platform.python_version(), "torch": torch.__version__,
                      "gpu": torch.cuda.get_device_name(0), "device": str(result.device),
                      "sum_of_squares": result.item()}), flush=True)


if __name__ == "__main__":
    main()
