"""Sample macOS CPU by executable without reading command arguments."""

import argparse
import os
import platform
import statistics
import subprocess
import sys
import time
from collections import Counter

GROUPS = {
    "Spotlight": ("mds", "mds_stores", "mdworker", "mdworker_shared", "mdsync"),
    "CoreSpotlight": ("corespotlightd", "managedcorespotlightd", "spotlightknowledged"),
    "iCloud Drive": ("bird", "com.apple.CloudDocs.iCloudDriveFileProvider"),
    "CloudKit": ("cloudd",),
    "File providers": ("fileproviderd",),
    "Syncthing": ("syncthing",),
    "Photos/media": (
        "photolibraryd",
        "mediaanalysisd",
        "photoanalysisd",
        "videoconversionservice",
        "cloudphotod",
    ),
    "Intelligence": (
        "intelligenceplatformd",
        "intelligenceflowd",
        "intelligencecontextd",
        "intelligencetasksd",
        "intelligenceplatformcomputeservice",
    ),
}


def snapshot(output):
    usage = Counter()
    for line in output.splitlines():
        if line.strip():
            cpu, name = line.split(maxsplit=1)
            usage[name.strip()] += float(cpu)
    if not usage:
        raise ValueError("empty process list")
    return usage


def groups(usage):
    totals = Counter()
    for name, cpu in usage.items():
        for label, members in GROUPS.items():
            key = name.lower()
            if key in members or (
                label == "CoreSpotlight" and key.startswith("spotlightknowledged.")
            ):
                totals[label] += cpu
    return totals


def summarize(samples):
    for name in sorted(set().union(*samples)):
        values = [sample[name] for sample in samples]
        yield (name, statistics.mean(values), max(values), sum(v >= 10 for v in values))


def report(samples, limit=None):
    print(f"{'name':40} {'mean':>7} {'peak':>7} {'>=10%':>8}")
    rows = sorted(summarize(samples), key=lambda row: row[1], reverse=True)
    for name, mean, peak, count in rows[:limit]:
        print(f"{name:40} {mean:7.1f} {peak:7.1f} {count:4}/{len(samples)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=13)
    parser.add_argument(
        "--interval", type=int, default=10, help="seconds between readings"
    )
    args = parser.parse_args()
    if args.samples < 2 or args.interval < 1:
        parser.error("use at least two samples and an interval of at least one second")
    if sys.platform != "darwin":
        parser.error("run this on the target Mac")

    print(
        f"{platform.node()} | macOS {platform.mac_ver()[0]} | {os.cpu_count()} logical CPUs",
        flush=True,
    )
    start = time.monotonic()
    samples = []
    for index in range(args.samples):
        time.sleep(max(0, start + index * args.interval - time.monotonic()))
        try:
            output = subprocess.check_output(
                ["/bin/ps", "-Ac", "-o", "pcpu=,comm="],
                text=True,
                errors="replace",
                timeout=5,
                env={**os.environ, "LC_ALL": "C"},
            )
            samples.append(snapshot(output))
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            sys.exit(f"process sampling failed at reading {index + 1}: {error}")

    print(
        f"{len(samples)} readings in {time.monotonic() - start:.1f}s. CPU % (100 = one core)"
    )
    print("\nSelected services (only those seen)")
    report([groups(sample) for sample in samples])
    print("\nTop executables by mean CPU (includes the services above)")
    report(samples, 12)


if __name__ == "__main__":
    main()
