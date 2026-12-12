import argparse


def parse():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "mode",
        nargs="?",
        default="demo",
        choices=["demo", "voice", "head", "gaze", "check", "mock", "devices"],
    )
    parser.add_argument("--device", type=int)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--mouth", action="store_true")
    parser.add_argument("--controlled", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--saved", action="store_true", help="Gaze: reuse the last calibration")
    parser.add_argument(
        "--sensitivity", type=float, default=1.0, help="Head reach multiplier (0.5 to 3, default 1)"
    )
    parser.add_argument(
        "--tapra",
        nargs="?",
        const="flash",
        choices=["flash", "scribe"],
        help="Upload detected speech to Tapra (metered)",
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Send 5 seconds of sample.wav instead of using microphone",
    )
    args = parser.parse_args()
    if not 0.5 <= args.sensitivity <= 3:
        parser.error("--sensitivity must be between 0.5 and 3")
    if args.tapra and args.mode not in ("voice", "demo"):
        parser.error("--tapra requires voice or demo mode")
    if args.sample and not (args.mode == "voice" and args.tapra):
        parser.error("--sample requires voice --tapra")
    return args
