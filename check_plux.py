"""Check the PLUX hub connection without scanning IMUs or recording data."""

import argparse

from movesense_recorder import PLUX_ADDRESS, MovesenseRecorder, _import_plux


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--address", default=PLUX_ADDRESS, help="PLUX address with its BTH prefix")
    mode.add_argument("--discover", action="store_true", help="list hubs visible to the PLUX SDK")
    args = parser.parse_args()

    recorder = MovesenseRecorder(plux_address=args.address)
    try:
        if args.discover:
            if not recorder.plux_sdk_found():
                print(recorder.plux_missing_message())
                return 1
            print("Searching for PLUX devices...", flush=True)
            try:
                devices = _import_plux(recorder.plux_api_dir).BaseDev.findDevices()
            except Exception as error:
                print(f"PLUX discovery failed: {error}")
                return 1
            if not devices:
                print("The PLUX SDK did not find any devices.")
                return 1
            for device in devices:
                print(device)
            return 0

        print(f"Connecting to PLUX hub at {args.address}...", flush=True)
        result = recorder.check_emg(timeout=40)
        print(result["message"])
        return 0 if result["connected"] else 1
    finally:
        recorder.close()


if __name__ == "__main__":
    raise SystemExit(main())
