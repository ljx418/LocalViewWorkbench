"""The terminal protocol of one controlled cleanup run.

This is a thin adaptation of the reviewed correction-05 terminal protocol. It
owns no product rule and no budget rule of its own: the caller supplies the
ledger reader, the settlement action, the retention action and the writer.
The obligations it keeps are the reviewed ones:

* every prepared generation is reconciled one to one against the identity that
  was captured while it was live; the expected identity is never synthesized
  from the terminal, and a generation without its captured identity stays
  unknown;
* the budget is settled only for a fully proven successful operation with
  exactly the expected number of real debits. Every other run keeps the whole
  reservation, even when the resources are already free;
* the complete evidence is synced before the capacity is released, and a
  terminal receipt that cannot be written is never a pass.
"""
from __future__ import annotations

import json

PASS_STATUS = "PASS_REAL_LOADED_RESTART_IMAGE"
EXPECTED_MODEL_ACTIONS = 2
LIVE_STATES = ("starting", "listening")


class TerminalProtocol:
    """The budget, the durable receipt order and the generation reconciliation.

    ``read_calls`` returns the observed number of real debits, ``settle``
    releases the reserved capacity, ``retain`` closes the reservation as
    retained and ``write`` persists one evidence document.
    """

    def __init__(self, *, read_calls, settle, retain, write, run_id=None,
                 pass_status=PASS_STATUS, expected_model_actions=EXPECTED_MODEL_ACTIONS):
        self._read_calls = read_calls
        self._settle = settle
        self._retain = retain
        self._write = write
        self._run_id = run_id
        self._pass_status = pass_status
        self._expected_model_actions = expected_model_actions

    def reconcile_generations(self, history, captured, proof, *, expected_generations=None):
        """Match every prepared generation with its captured early identity.

        ``history`` is the list of the prepared generation records, ``captured``
        maps a nonce to its captured identity and its original wrapper object,
        and ``proof`` returns the terminal proof of one generation.
        """
        observations = []
        known = True
        nonces = [native.get("nonce") for native in history]
        if len(set(nonces)) != len(nonces):
            # Two generations with one nonce are never two generations.
            known = False
        for native in history:
            record = captured.get(native.get("nonce"))
            value = proof(native)
            expected = record.get("identity") if record else None
            wrapper = record.get("wrapper") if record else None
            matched = bool(record and expected
                           and expected.get("state") in LIVE_STATES
                           and native is record.get("native")
                           and value.get("nonce") == native.get("nonce") == expected.get("nonce")
                           and value.get("state") == "exited"
                           and value.get("listener_owned") is False
                           and type(expected.get("pid")) is int and expected["pid"] > 0
                           and type(expected.get("birth_ticks")) is int and expected["birth_ticks"] > 0
                           and value.get("pid") == expected["pid"]
                           and value.get("birth_ticks") == expected["birth_ticks"]
                           and wrapper is not None and wrapper.returncode == 0)
            observations.append({"proof": value, "expected": expected, "matched": matched,
                                 "wrapper_returncode": wrapper.returncode if wrapper is not None else None})
            known = known and matched
        if expected_generations is not None and len(history) != expected_generations:
            known = False
        known = known and len(history) == len(captured)
        return known, observations

    def settle_budget(self, result, *, actual_calls=None, operation_status, known, errors):
        """Settle only a fully proven successful operation.

        A failed operation, a cleanup that is not fully known, any error, any
        blocking record or a debit count that is not exactly the expected one
        keeps the whole reservation.
        """
        if actual_calls is None:
            try:
                actual_calls = self._read_calls()
            except BaseException as error:  # noqa: BLE001
                errors.append({"step": "budget.read", "error": type(error).__name__})
                actual_calls = None
        result["model_actions"] = actual_calls
        if (known and not errors and operation_status == self._pass_status
                and type(actual_calls) is int and actual_calls == self._expected_model_actions):
            prepared = {**result, "status": "EVIDENCE_COMPLETE_PENDING_SETTLEMENT",
                        "operation_status": operation_status, "known_terminal": True,
                        "settlement_expected": {"run_id": self._run_id,
                                                "actual_model_actions": actual_calls}}
            try:
                # The complete evidence is synced BEFORE the capacity is released.
                self._write("receipt.prepared.json", prepared)
            except BaseException as error:  # noqa: BLE001
                errors.append({"step": "evidence.prepared_write", "error": type(error).__name__})
            else:
                try:
                    result["authorization_terminal"] = self._settle(actual_calls)
                except BaseException as error:  # noqa: BLE001
                    errors.append({"step": "budget.settle", "error": type(error).__name__})
                else:
                    return True
        # Every other run keeps the whole reservation.
        try:
            self._retain()
            result["authorization_terminal"] = "RESERVATION_RETAINED"
        except BaseException as error:  # noqa: BLE001
            errors.append({"step": "budget.retain", "error": type(error).__name__})
            result["authorization_terminal"] = "RESERVATION_TERMINAL_UNKNOWN"
        result["status"] = "FAIL_OR_BLOCKED"
        return False

    def finish(self, result, *, operation_status, known, errors, actual_calls=None):
        """The durable order: prepared evidence, settlement, terminal receipt."""
        known = self.settle_budget(result, actual_calls=actual_calls,
                                   operation_status=operation_status, known=known, errors=errors)
        if errors:
            result["status"] = "FAIL_OR_BLOCKED"
        result["known_terminal"] = known
        try:
            self._write("receipt.json", result)
        except BaseException as error:  # noqa: BLE001
            result.update(status="FAIL_OR_BLOCKED", known_terminal=False,
                          terminal_error="FINAL_RECEIPT_WRITE_FAILED")
            print(json.dumps({"status": "TERMINAL_RECEIPT_WRITE_FAILED",
                              "error": type(error).__name__}))
            return False, result
        return bool(known and result.get("status") == self._pass_status), result
