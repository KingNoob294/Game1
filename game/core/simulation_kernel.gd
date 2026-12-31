class_name SimulationKernel
extends RefCounted

var paused: bool = false
var elapsed_seconds: float = 0.0

func pause() -> void:
    paused = true

func resume() -> void:
    paused = false

func advance(delta_seconds: float) -> Error:
    if not is_finite(delta_seconds) or delta_seconds < 0.0:
        return ERR_INVALID_PARAMETER
    if paused or is_zero_approx(delta_seconds):
        return OK
    elapsed_seconds += delta_seconds
    return OK
