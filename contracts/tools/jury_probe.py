# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""Wrong Model Court jury probe: how does one validator's model read the disputed questions?

A measurement tool, not part of the court. read(prompt) has the leader run the court's prompt with its own model and
returns the raw answer (capped). Validators accept any well-formed answer: this contract decides nothing and holds
nothing. The leader's model is visible in the transaction's consensus data. Test GEN only.
"""
from genlayer import *

import json


class JuryProbe(gl.Contract):
    n: u256

    def __init__(self):
        self.n = u256(0)

    @gl.public.write
    def read(self, prompt: str) -> str:
        def leader_fn() -> str:
            try:
                r = gl.nondet.exec_prompt(prompt, response_format="json")
                return (json.dumps(r) if isinstance(r, (dict, list)) else str(r))[:6000]
            except Exception as e:  # noqa: BLE001
                return "ERROR " + str(e)[:200]

        def validator_fn(res) -> bool:
            return isinstance(res, gl.vm.Return) and isinstance(res.calldata, str)

        r = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        self.n = u256(int(self.n) + 1)
        return r
