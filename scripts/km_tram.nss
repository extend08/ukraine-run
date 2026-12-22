// Each line has one neutral vehicle following its own closed polyline.
void AdvanceLine(object area, string model, int line, int count)
{
    if (count < 2) return;
    object vehicle = GetLocalObject(area, model);
    if (!GetIsObjectValid(vehicle))
    {
        float angle = VectorToAngle(Track(1, line) - Track(0, line));
        vehicle = CreateObject(OBJECT_TYPE_CREATURE, model, Location(area, Track(0, line), angle));
        if (!GetIsObjectValid(vehicle)) return;
        SetLocalObject(area, model, vehicle);
        SetLocalInt(vehicle, "km_next", 1);
        SetPlotFlag(vehicle, TRUE);
        SetAILevel(vehicle, AI_LEVEL_NORMAL);
        ApplyEffectToObject(DURATION_TYPE_PERMANENT, SupernaturalEffect(EffectCutsceneGhost()), vehicle);
    }
    int n = GetLocalInt(vehicle, "km_next");
    vector dest = Track(n, line);
    float distance = VectorMagnitude(dest - GetPosition(vehicle));
    int stalled = GetLocalInt(vehicle, "km_stall");
    float prior = GetLocalFloat(vehicle, "km_gap");
    if (prior > 0.0 && distance > prior - 0.04) stalled++;
    else stalled = 0;
    // Skip inaccessible points rather than holding the entire line.
    if (distance < 1.10 || stalled >= 10)
    {
        n = (n + 1) % count;
        SetLocalInt(vehicle, "km_next", n);
        dest = Track(n, line);
        distance = VectorMagnitude(dest - GetPosition(vehicle));
        stalled = 0;
        AssignCommand(vehicle, ClearAllActions());
        AssignCommand(vehicle, ActionMoveToLocation(Location(area, dest, 0.0), line != 0));
    }
    else if (GetCurrentAction(vehicle) != ACTION_MOVETOPOINT)
    {
        AssignCommand(vehicle, ActionMoveToLocation(Location(area, dest, 0.0), line != 0));
    }
    SetLocalFloat(vehicle, "km_gap", distance);
    SetLocalInt(vehicle, "km_stall", stalled);
}

void AdvanceTransit(object area)
{
    AdvanceLine(area, "km_tram", 0, KM_TRACK);
    AdvanceLine(area, "km_22a", 1, KM_BUS_A);
    AdvanceLine(area, "km_22b", 2, KM_BUS_B);
}
