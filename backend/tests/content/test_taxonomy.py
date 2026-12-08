from nexgauge.evidence.catalog import get_skills
from nexgauge.taxonomy.directions import get_direction_catalog, get_directions


def test_direction_targets_cover_the_versioned_skill_inventory():
    skills = get_skills()
    keys = {skill["key"] for skill in skills}
    assert len(keys) == len(skills) == 12
    assert all(skill["key"].startswith(f"{skill['dimension_key']}.") for skill in skills)
    directions = get_direction_catalog()
    assert {row["key"] for row in directions} == {row["key"] for row in get_directions()}
    for direction in directions:
        targets = direction["targets"]
        assert len(targets) == len(keys)
        assert {target["skill_key"] for target in targets} == keys
        assert all(target["criticality"] in {"core", "supporting"} for target in targets)
        assert all(target["target_level"] in {1, 2} for target in targets)
