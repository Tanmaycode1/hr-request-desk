import argparse
import asyncio
import os

from dotenv import load_dotenv

from .domain import ROOT

load_dotenv(ROOT / ".env")


def main():
    parser = argparse.ArgumentParser(description="Standalone HR request desk")
    parser.add_argument("command", choices=["serve", "credentials", "evaluate", "probe"])
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.command == "serve":
        import uvicorn

        uvicorn.run("hrdesk.app:app", host="127.0.0.1", port=args.port)
    elif args.command == "credentials":
        print("Employee login: choose EMP001–EMP010 / demo-employee")
        print("HR reviewer: hr-admin / " + os.getenv("HR_ADMIN_PASSWORD", "Not configured"))
    elif args.command == "evaluate":
        from .evaluate import evaluate

        asyncio.run(evaluate())
    elif args.command == "probe":
        from agents import Agent, Runner

        from .engine import CONFIG, gateway_model

        async def probe():
            try:
                r = await Runner.run(
                    Agent(name="Gateway connectivity check", model=gateway_model()),
                    "Reply exactly OK.",
                    max_turns=1,
                    run_config=CONFIG,
                )
                print("Gateway model response:", r.final_output)
            except Exception as exc:
                print("Gateway check failed:", type(exc).__name__)
                raise SystemExit(1) from None

        asyncio.run(probe())


if __name__ == "__main__":
    main()
