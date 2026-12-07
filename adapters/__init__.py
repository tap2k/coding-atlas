"""Adapters do invocation only: how to run a product headless in a directory with an
instruction and a model. Contract:

  NAME, PERMISSION_MODE
  argv(instruction, model, out_file, cwd) -> list[str]
  continue_argv(reply, model, out_file, cwd) -> list[str]   # second turn, same session
  env(iso_dir) -> dict                                       # extra env for the run
  parse_output(stdout, stderr, out_file_text) -> (message, served_model, meter)
      # message: the agent's final text to the user; served_model: what the product says
      # it used, or None; meter: tokens/cost/api turns as the product reports them (dict,
      # keys may be missing). All from the product's machine-readable output; nothing
      # else is read from it.

Meter convention 2 (manifest `meter_convention`, December 2026 on): input_tokens is uncached input
only; cache_read_tokens and cache_write_tokens apart; output_tokens is everything generated,
reasoning included; reasoning_tokens is that subset where reported. cost_usd is billed spend only;
cost_usd_notional is a product's own list-price estimate on a subscription run. Earlier cells use
each product's native definitions and lack the cache-write and reasoning fields.

  manifest_extras() -> dict                                   # optional: run config to record
  hide_user_files() -> restore_fn                            # optional
  version() -> list[str]
"""
import importlib


def load(name: str):
    return importlib.import_module(f"adapters.{name.replace('-', '_')}")
