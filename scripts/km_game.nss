// Ukraine Run for Aurora / NWN:EE. Coordinates are game metres.
// All transient player state is scoped to the PC. No changes to equipment.
#include "km_route"
#include "km_panel"
#include "km_sedan"

void Notice(object pc, string msg)
{
    SendMessageToPC(pc, "[Ukraine Run] " + msg);
    PostString(pc, msg, 2, 2, SCREEN_ANCHOR_TOP_LEFT,
               4.5, 0xFFC158FF, 0xFFC15800, 610);
}

string Bearing(vector delta)
{
    float a = VectorToAngle(delta);
    if (a < 0.0) a += 360.0;
    if (a < 22.5 || a >= 337.5) return "E";
    if (a < 67.5) return "NE";
    if (a < 112.5) return "N";
    if (a < 157.5) return "NW";
    if (a < 202.5) return "W";
    if (a < 247.5) return "SW";
    if (a < 292.5) return "S";
    return "SE";
}

string Compass(object pc, vector dest)
{
    vector d = dest - GetPosition(pc);
    d.z = 0.0;
    int meters = FloatToInt(VectorMagnitude(d) + 0.5);
    if (meters < 1) return "here";
    return Bearing(d) + " " + IntToString(meters) + " m";
}

void RemoveParked(object pc)
{
    object bike = GetLocalObject(pc, "km_bike");
    if (GetIsObjectValid(bike)) DestroyObject(bike);
    DeleteLocalObject(pc, "km_bike");
}

void Park(object pc, vector pos, float angle)
{
    RemoveParked(pc);
    location loc = Location(GetArea(pc), pos, angle);
    object bike = CreateObject(OBJECT_TYPE_CREATURE, "km_car", loc);
    if (GetIsObjectValid(bike))
    {
        SetPlotFlag(bike, TRUE);
        SetLocalObject(pc, "km_bike", bike);
    }
    // A fallback location lets the ride start if the engine cannot fit an NPC
    // between nearby obstacles. The normal path always uses the actual bike.
    SetLocalLocation(pc, "km_park", loc);
}

vector BikePosition(object pc)
{
    object bike = GetLocalObject(pc, "km_bike");
    if (GetIsObjectValid(bike)) return GetPosition(bike);
    return GetPositionFromLocation(GetLocalLocation(pc, "km_park"));
}

void RestoreRider(object pc)
{
    if (!GetLocalInt(pc, "km_riding")) return;
    SetCreatureAppearanceType(pc, GetLocalInt(pc, "km_original"));
    ReturnSedan(pc);
    effect e = GetFirstEffect(pc);
    while (GetIsEffectValid(e))
    {
        if (GetEffectTag(e) == "km_tact" || GetEffectTag(e) == "km_vaz") RemoveEffect(pc, e);
        e = GetNextEffect(pc);
    }
    DeleteLocalInt(pc, "km_riding");
    DeleteLocalInt(pc, "km_original");
}

int Ride(object pc)
{
    if (GetLocalInt(pc, "km_riding")) return TRUE;
    vector pos = BikePosition(pc);
    if (VectorMagnitude(pos - GetPosition(pc)) > 5.0)
    {
        Notice(pc, "Move closer to the Honda Tact. " + Compass(pc, pos));
        return FALSE;
    }
    SetLocalInt(pc, "km_original", GetAppearanceType(pc));
    SetLocalInt(pc, "km_riding", TRUE);
    RemoveParked(pc);
    SetCreatureAppearanceType(pc, KM_RIDER);
    effect speed = TagEffect(ExtraordinaryEffect(EffectMovementSpeedIncrease(85)), "km_tact");
    ApplyEffectToObject(DURATION_TYPE_PERMANENT, speed, pc);
    Notice(pc, "Honda Tact ready. Ride freely or start a delivery.");
    return TRUE;
}

void TakeSedan(object pc)
{
    object area = GetArea(pc);
    InitSedans(area);
    int slot = NearestSedan(pc);
    object car = SedanAt(area, slot);
    if (slot == 0 || !GetIsObjectValid(car) || GetAppearanceType(car) != APPEARANCE_TYPE_DOG)
    {
        Notice(pc, "No VAZ available right now.");
        return;
    }
    if (GetDistanceBetween(pc, car) > 5.0)
    {
        Notice(pc, "Move closer to a red VAZ. " + Compass(pc, GetPosition(car)));
        return;
    }
    // Keep the scooter where the player switched vehicles.
    if (GetLocalInt(pc, "km_riding"))
    {
        RestoreRider(pc);
        float a = GetFacing(pc);
        Park(pc, GetPosition(pc) + AngleToVector(a + 90.0) * 1.6, a);
    }
    int original = GetAppearanceType(pc);
    SetCreatureAppearanceType(pc, APPEARANCE_TYPE_DOG);
    if (GetAppearanceType(pc) != APPEARANCE_TYPE_DOG)
    {
        SetCreatureAppearanceType(pc, original);
        Notice(pc, "Unable to enter this VAZ.");
        return;
    }
    SetLocalInt(pc, "km_original", original);
    SetLocalInt(pc, "km_riding", TRUE);
    SetLocalInt(pc, "km_sedan", slot);
    SetLocalObject(pc, "km_garage", area);
    SetLocalObject(area, SedanKey(slot) + "_driver", pc);
    DeleteLocalObject(area, SedanKey(slot));
    DestroyObject(car);
    effect speed = TagEffect(ExtraordinaryEffect(EffectMovementSpeedIncrease(99)), "km_vaz");
    ApplyEffectToObject(DURATION_TYPE_PERMANENT, speed, pc);
    Notice(pc, "VAZ 2106. Type !auto to park or !reset for your Tact.");
}

void EndRoute(object pc)
{
    object patrol = GetLocalObject(pc, "km_cop");
    if (GetIsObjectValid(patrol)) DestroyObject(patrol);
    DeleteLocalObject(pc, "km_cop");
    DeleteLocalInt(pc, "km_stop");
    DeleteLocalInt(pc, "km_time");
    DeleteLocalInt(pc, "km_heat");
    DeleteLocalInt(pc, "km_elapsed");
    DeleteLocalInt(pc, "km_reward");
}

void BeginRoute(object pc)
{
    if (!Ride(pc)) return;
    SetLocalLocation(pc, "km_trail", GetLocation(pc));
    SetLocalLocation(pc, "km_sample", GetLocation(pc));
    SetLocalInt(pc, "km_stop", 1);
    SetLocalInt(pc, "km_time", 110);
    Notice(pc, "1/4   " + StopName(1) + "   |   " + Compass(pc, Target(1)));
}

void StartPatrol(object pc)
{
    // Follow the actual route, starting from where the scooter was 3s ago.
    // This avoids guessing a point which might be inside a building.
    location trail = GetLocalLocation(pc, "km_trail");
    if (!GetIsObjectValid(GetAreaFromLocation(trail))) trail = GetLocation(pc);
    object cop = CreateObject(OBJECT_TYPE_CREATURE, "km_patrol", trail);
    if (!GetIsObjectValid(cop)) return;
    SetPlotFlag(cop, TRUE);
    SetAILevel(cop, AI_LEVEL_HIGH);
    SetLocalObject(pc, "km_cop", cop);
    ApplyEffectToObject(DURATION_TYPE_PERMANENT, ExtraordinaryEffect(EffectMovementSpeedIncrease(45)), cop);
    AssignCommand(cop, ActionMoveToObject(pc, TRUE, 1.5));
    SendMessageToPC(pc, "Patrol on your tail. Keep moving until the last stop.");
}

void Checkpoint(object pc, int n)
{
    int cash = GetLocalInt(pc, "km_reward") + 100;
    if (n == KM_STOPS)
    {
        int elapsed = (GetLocalInt(pc, "km_elapsed") + 1) / 2;
        int record = GetLocalInt(pc, "km_best");
        if (record == 0 || elapsed < record) SetLocalInt(pc, "km_best", elapsed);
        cash += GetLocalInt(pc, "km_time") / 2;
        SetLocalInt(pc, "km_cash", GetLocalInt(pc, "km_cash") + cash);
        EndRoute(pc);
        Notice(pc, "Delivered in " + IntToString(elapsed) + " s   |   +" + IntToString(cash) + " UAH");
        return;
    }
    SetLocalInt(pc, "km_reward", cash);
    SetLocalInt(pc, "km_stop", n + 1);
    SetLocalInt(pc, "km_time", GetLocalInt(pc, "km_time") + 70);
    if (n == 2) StartPatrol(pc);
    Notice(pc, IntToString(n + 1) + "/4   " + StopName(n + 1) + "   |   +35 s");
}

void RunRoute(object pc, int n)
{
    int elapsed = GetLocalInt(pc, "km_elapsed") + 1;
    int remaining = GetLocalInt(pc, "km_time") - 1;
    SetLocalInt(pc, "km_elapsed", elapsed);
    SetLocalInt(pc, "km_time", remaining);
    if (remaining < 0)
    {
        EndRoute(pc);
        Notice(pc, "Time expired. Start another job when ready.");
        return;
    }
    if (elapsed % 6 == 0)
    {
        SetLocalLocation(pc, "km_trail", GetLocalLocation(pc, "km_sample"));
        SetLocalLocation(pc, "km_sample", GetLocation(pc));
    }
    if (VectorMagnitude(Target(n) - GetPosition(pc)) <= 6.0)
    {
        Checkpoint(pc, n);
        return;
    }
    object cop = GetLocalObject(pc, "km_cop");
    if (!GetIsObjectValid(cop)) return;
    if (elapsed % 4 == 0 && GetCurrentAction(cop) != ACTION_MOVETOPOINT)
        AssignCommand(cop, ActionMoveToObject(pc, TRUE, 1.5));
    int heat = GetLocalInt(pc, "km_heat");
    if (GetDistanceBetween(pc, cop) < 5.5) heat++;
    else if (heat > 0) heat--;
    SetLocalInt(pc, "km_heat", heat);
    if (heat >= 10)
    {
        EndRoute(pc);
        Notice(pc, "Stopped by the patrol. Job cancelled.");
    }
}

void ShowPanel(object pc)
{
    NuiCreate(pc, Dashboard(), "ukrainerun", "km_ui");
}

void UpdatePanel(object pc)
{
    int token = NuiFindWindow(pc, "ukrainerun");
    int riding = GetLocalInt(pc, "km_riding");
    int stop = GetLocalInt(pc, "km_stop");
    int pin = GetLocalInt(pc, "km_pin");
    int best = GetLocalInt(pc, "km_best");
    int heat = GetLocalInt(pc, "km_heat");
    int speed = GetLocalInt(pc, "km_speed");
    string state = "FREE RIDE    /    " + IntToString(GetLocalInt(pc, "km_cash")) + " UAH";
    string route = "BAM   /   Sotsmisto";
    string tip = "Next selects a place   /   !auto for VAZ";
    string rideLabel = "Park";
    string jobLabel = "Job";
    string gauge = IntToString(speed) + " km/h";
    float bar = IntToFloat(speed) / 45.0;
    json tint = JsonParse("{\"r\":98,\"g\":213,\"b\":216,\"a\":255}");
    if (!riding)
    {
        rideLabel = "Ride";
        route = "Blue Honda Tact    /    " + Compass(pc, BikePosition(pc));
        tip = "Ride for Tact   /   !auto near a red VAZ";
        gauge = "On foot    /    " + gauge;
        bar = 0.0;
    }
    if (GetLocalInt(pc, "km_sedan"))
    {
        route = "VAZ 2106    /    BAM - Sotsmisto";
        tip = "Park to leave    /    !reset for Tact";
    }
    if (best > 0) gauge += "    /    Best " + IntToString(best) + " s";
    if (pin > 0 && stop == 0)
    {
        route = IntToString(pin) + "   /   " + StopName(pin);
        gauge = Compass(pc, Target(pin)) + "    /    " + IntToString(speed) + " km/h";
        tip = "Next changes pin    /    !pin 0 clears";
        if (VectorMagnitude(Target(pin) - GetPosition(pc)) <= 3.0)
            tip = "You are here. Select Next to explore.";
    }
    if (stop > 0)
    {
        jobLabel = "Cancel";
        state = "COURIER   " + IntToString(stop) + "/4     /     " +
                IntToString((GetLocalInt(pc, "km_time") + 1) / 2) + " s left";
        route = StopName(stop);
        gauge = Compass(pc, Target(stop)) + "    /    " + IntToString(speed) + " km/h";
        tip = "Ride within 6 m of the map pin";
        object cop = GetLocalObject(pc, "km_cop");
        if (GetIsObjectValid(cop))
        {
            tip = "Patrol " + IntToString(FloatToInt(GetDistanceBetween(pc, cop))) +
                  " m    /    Avoid a full red bar";
            bar = IntToFloat(heat) / 10.0;
            tint = JsonParse("{\"r\":237,\"g\":88,\"b\":82,\"a\":255}");
        }
    }
    if (token <= 0)
    {
        // The route stays playable via chat even if the UI is closed.
        if (stop > 0 || pin > 0)
        {
            PostString(pc, state + "   " + route, 2, 4, SCREEN_ANCHOR_TOP_LEFT,
                       1.1, 0xFFC158FF, 0xFFC158FF, 611);
            PostString(pc, gauge + "   " + tip, 2, 5, SCREEN_ANCHOR_TOP_LEFT,
                       1.1, 0x81DEDFFF, 0x81DEDFFF, 612);
        }
        return;
    }
    if (bar > 1.0) bar = 1.0;
    NuiSetBind(pc, token, "state", JsonString(state));
    NuiSetBind(pc, token, "route", JsonString(route));
    NuiSetBind(pc, token, "gauge", JsonString(gauge));
    NuiSetBind(pc, token, "tip", JsonString(tip));
    NuiSetBind(pc, token, "bar", JsonFloat(bar));
    NuiSetBind(pc, token, "tint", tint);
    NuiSetBind(pc, token, "rideLabel", JsonString(rideLabel));
    NuiSetBind(pc, token, "jobLabel", JsonString(jobLabel));
}

void View(object pc, int overhead)
{
    SetLocalInt(pc, "km_top", overhead);
    if (overhead)
    {
        SetCameraMode(pc, CAMERA_MODE_TOP_DOWN);
        AssignCommand(pc, SetCameraFacing(0.0, 21.0, 65.0));
    }
    else
    {
        SetCameraMode(pc, CAMERA_MODE_CHASE_CAMERA);
        AssignCommand(pc, SetCameraFacing(-1.0, 11.0, 26.0));
    }
}

void Help(object pc)
{
    SendMessageToPC(pc, "UKRAINE RUN  /  Take the dark blue Honda Tact from BAM to Sotsmisto.");
    SendMessageToPC(pc, "Move with the usual controls or click the road. M shows numbered stops.");
    SendMessageToPC(pc, "!ride  mount / park    !job  start / cancel    !cam  change view");
    SendMessageToPC(pc, "!auto  drive or park a red VAZ near pins 4, 1, 2 and 14. !reset for your Tact.");
    SendMessageToPC(pc, "!pin  next place    !pin 1-" + IntToString(KM_PINS) + "  set destination    !pin 0  clear");
    SendMessageToPC(pc, "!reset  return to Dunaiska 45    !hud  reopen controls    !help  commands");
}

void Command(object pc, string cmd)
{
    if (!GetLocalInt(pc, "km_ready")) return;
    int sedan = GetLocalInt(pc, "km_sedan");
    if (cmd == "auto" && !sedan)
    {
        TakeSedan(pc);
    }
    else if (cmd == "ride" || cmd == "tact" || cmd == "car" || cmd == "auto")
    {
        if (!GetLocalInt(pc, "km_riding")) Ride(pc);
        else
        {
            EndRoute(pc);
            RestoreRider(pc);
            if (sedan)
            {
                if (cmd == "tact") Ride(pc);
                else Notice(pc, "VAZ parked. !auto to drive or !ride near your Tact.");
            }
            else
            {
                float facing = GetFacing(pc);
                Park(pc, GetPosition(pc) + AngleToVector(facing - 90.0) * 1.8, facing);
                Notice(pc, "Parked. Press Ride near the Honda Tact.");
            }
        }
    }
    else if (cmd == "job")
    {
        if (!GetLocalInt(pc, "km_stop")) BeginRoute(pc);
        else
        {
            EndRoute(pc);
            Notice(pc, "Job cancelled. Free ride.");
        }
    }
    else if (cmd == "reset")
    {
        EndRoute(pc);
        DeleteLocalInt(pc, "km_pin");
        RestoreRider(pc);
        AssignCommand(pc, ClearAllActions());
        AssignCommand(pc, JumpToLocation(Location(GetArea(pc), Depot(), KM_BEARING)));
        Park(pc, Depot() + AngleToVector(KM_BEARING) * 3.0, KM_BEARING);
        Notice(pc, "BAM   /   Dunaiska 45. Honda Tact nearby.");
    }
    else if (cmd == "pin" || GetStringLeft(cmd, 4) == "pin ")
    {
        if (GetLocalInt(pc, "km_stop"))
        {
            Notice(pc, "Finish or cancel your job to change destination.");
            return;
        }
        int pin = (GetLocalInt(pc, "km_pin") + 1) % (KM_PINS + 1);
        if (cmd != "pin") pin = StringToInt(GetStringRight(cmd, GetStringLength(cmd) - 4));
        if (pin < 0 || pin > KM_PINS)
        {
            Notice(pc, "Choose a pin number from 0 to " + IntToString(KM_PINS) + ".");
            return;
        }
        SetLocalInt(pc, "km_pin", pin);
        if (pin == 0) Notice(pc, "Free ride. Destination cleared.");
        else Notice(pc, StopName(pin) + "   |   " + Compass(pc, Target(pin)));
    }
    else if (cmd == "cam") View(pc, !GetLocalInt(pc, "km_top"));
    else if (cmd == "hud") ShowPanel(pc);
    else Help(pc);
    UpdatePanel(pc);
}

void TickRider(object pc)
{
    if (GetLocalInt(pc, "km_init"))
    {
        DeleteLocalInt(pc, "km_init");
        SetAreaTileBorderDisabled(GetArea(pc), TRUE);
        ExploreAreaForPlayer(GetArea(pc), pc);
        InitSedans(GetArea(pc));
        if (!GetLocalInt(pc, "km_ready"))
        {
            SetLocalInt(pc, "km_ready", TRUE);
            Park(pc, Depot() + AngleToVector(KM_BEARING) * 3.0, KM_BEARING);
            View(pc, FALSE);
        }
        ShowPanel(pc);
        Help(pc);
        Notice(pc, "BAM   /   Dunaiska 45   /   Press Ride or type !ride");
    }
    if (!GetLocalInt(pc, "km_ready")) return;
    location old = GetLocalLocation(pc, "km_last");
    location now = GetLocation(pc);
    int speed = 0;
    if (GetAreaFromLocation(old) == GetArea(pc))
        speed = FloatToInt(GetDistanceBetweenLocations(old, now) * 7.2 + 0.5);
    if (speed < 0 || speed > 120) speed = 0;
    SetLocalInt(pc, "km_speed", speed);
    SetLocalLocation(pc, "km_last", now);
    int stop = GetLocalInt(pc, "km_stop");
    if (stop > 0) RunRoute(pc, stop);
    UpdatePanel(pc);
}
