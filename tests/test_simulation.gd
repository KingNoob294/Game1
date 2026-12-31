extends SceneTree

const Region = preload("res://game/core/region_state.gd")
const Country = preload("res://game/core/country_state.gd")
const World = preload("res://game/core/world_state.gd")
const Kernel = preload("res://game/core/simulation_kernel.gd")

func _initialize() -> void:
    _test_region_validation_and_serialization()
    _test_world_registry_and_ownership()
    _test_simulation_pause_and_resume()
    print("PASS: Godot core simulation tests")
    quit(0)

func _test_region_validation_and_serialization() -> void:
    var region = Region.new("region-a", Region.Terrain.PLAINS, 12.5)
    assert(region.is_valid(), "Valid region must be accepted")
    assert(region.to_dictionary()["area_value"] == 12.5, "Area value must round-trip")
    var invalid_region = Region.new("", Region.Terrain.MOUNTAINS, -1.0)
    assert(not invalid_region.is_valid(), "Invalid region must be rejected")

func _test_world_registry_and_ownership() -> void:
    var world = World.new()
    var country = Country.new("country-a", "Country A")
    var region = Region.new("region-a", Region.Terrain.HIGHLANDS, 7.0)
    assert(world.add_country(country) == OK, "Country registration failed")
    assert(world.add_region(region) == OK, "Region registration failed")
    assert(world.add_country(country) == ERR_ALREADY_EXISTS, "Duplicate country must fail")
    assert(world.set_region_owner("region-a", "missing-country") == ERR_DOES_NOT_EXIST,
        "Unknown owner must be rejected")
    assert(world.set_region_owner("region-a", "country-a") == OK, "Ownership assignment failed")
    assert(world.get_region("region-a").owner_id == "country-a", "Owner was not stored")

func _test_simulation_pause_and_resume() -> void:
    var kernel = Kernel.new()
    assert(kernel.advance(1.25) == OK, "Clock advance failed")
    assert(is_equal_approx(kernel.elapsed_seconds, 1.25), "Elapsed time mismatch")
    kernel.pause()
    assert(kernel.advance(4.0) == OK, "Paused advance should be a no-op")
    assert(is_equal_approx(kernel.elapsed_seconds, 1.25), "Paused clock advanced")
    kernel.resume()
    assert(kernel.advance(0.75) == OK, "Clock resume failed")
    assert(is_equal_approx(kernel.elapsed_seconds, 2.0), "Resumed clock mismatch")
    assert(kernel.advance(-1.0) == ERR_INVALID_PARAMETER, "Negative delta must fail")
