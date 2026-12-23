#pragma once

#include <algorithm>
#include <cmath>
#include <numbers>

namespace Dnipro
{
// Coordinates stay in the map's metres, east/north. Heading is clockwise
// from north in radians. Only the Unreal adapter converts to centimetres.
struct Input
{
    double throttle = 0, turn = 0;
    bool stop = false, sprint = false;
};

struct Camera
{
    double x, y, height, yaw, pitch;
    double fov; // Vertical degrees. Pitch is positive looking up.
    bool hide;
};

// Movement, braking and orbit camera, checked by tools/unreal/test_drive.cpp.
// Plain C++ so the tests can simulate many trips without Unreal or a display.
struct DriveSim
{
    double x = 0, y = 0, yaw = 0, speed = 0, steer = 0;
    double eye = 0, orbit = 0, tilt = 0, zoom = 1;
    double follow = 1, sensitivity = 1, steering = 1;
    int mode = 0; // 0 chase, 1 first person, 2 overhead
    bool rear = false, ride = true, car = false, brake = false, autoCenter = true;
    bool air = false; // on foot: feet off the ground; the pawn integrates the height
    bool strafe = false; // on foot: keep facing the camera's way (aiming) and step sideways
    double wish = 0;     // on foot: the speed the legs are trying to reach (m/s)
    static constexpr double footBrake = 5.5; // on foot: speed decays as exp(-footBrake t) with no input
    double carLength = 4.13, carTop = 27.5, carAccel = 5.3, carTurn = .60, carBrake = 10;
    double damage = 0; // Restored from the selected vehicle on each seat change.
    // Dynamics. slide is the body's speed to its own right (m/s), spin its yaw
    // rate, clockwise (rad/s). The pawn sets grip from the ground under the
    // wheels: 1 dry asphalt, about .6 grass and sand.
    double slide = 0, spin = 0, grip = 1;
    int drivetrain = 1;            // driven wheels: 0 front, 1 rear, 2 all
    double surge = 0, sway = 0;    // acceleration forward and to the right (m/s2), for the suspension
    double skid[2] = {};           // front and rear tyres: 0 rolling .. 1 sliding
    double lean = 0;               // scooter: into the turn, right positive (radians)
    double road = 0;               // angle of the front wheels, right positive (radians)
    double rpm = 850;
    int gear = 1;

    void reset(double east, double north, double heading)
    {
        x = east;
        y = north;
        yaw = heading;
        speed = steer = pedal = stopping = reverseWait = walkX = walkY = 0;
        slide = spin = surge = sway = lean = road = shifting = skid[0] = skid[1] = 0;
        rpm = 850;
        gear = 1;
        damage = 0;
        brake = false;
        center();
    }

    void center()
    {
        pin = 0;
        rear = false;
        orbit = tilt = hold = 0;
        walkEye = eye = yaw;
        cut = true;
    }

    bool inspecting() const { return pin > 0; }

    // On foot: the way the body travels, clockwise from north (radians).
    double course() const { return std::atan2(walkX, walkY); }

    // On foot, for staged shots: walk at a speed along a course without moving.
    void stage(double metres, double heading, double target)
    {
        walkX = metres * std::sin(heading);
        walkY = metres * std::cos(heading);
        speed = metres;
        wish = target;
    }

    // Preserve the street-aligned vehicle heading when looking at a building.
    // A photo view: where to look, its tilt and lens, and how far the view
    // back is turned aside.
    void inspectAt(int oneBasedPin, double viewYaw, double viewPitch = -.109, double viewFov = 60., double viewBack = 0.)
    {
        center();
        pin = oneBasedPin;
        pinPitch = viewPitch;
        pinFov = viewFov;
        pinBack = viewBack;
        orbit = angle(viewYaw - yaw);
        eye = viewYaw;
    }

    // Raw mouse movement in pixels, positive right/down.
    void look(double dx, double dy)
    {
        if (dx == 0 && dy == 0) return;
        const double factor = sensitivity * .003;
        double& axis = ride ? orbit : walkEye;
        axis = angle(axis + dx * factor);
        const bool first = mode == 1 || inspecting();
        tilt = std::clamp(tilt - dy * factor * .86, first ? -1.16 : -.835, first ? 1.38 : .405);
        hold = 1.12;
    }

    void wheel(double notches)
    {
        zoom = std::clamp(zoom * std::exp(-.12 * std::clamp(notches, -10., 10.)), .66, 1.72);
    }

    // canMove(east,north,heading) tests the complete hull at a candidate
    // pose. It is a predicate. Only a successful candidate changes position.
    template<class CanMove>
    void step(double dt, Input input, CanMove&& canMove)
    {
        if (!(dt > 0)) return;
        dt = (std::min)(.12, dt);
        input.throttle = std::clamp(input.throttle, -1., 1.);
        input.turn = std::clamp(input.turn, -1., 1.);
        if (inspecting() && (input.throttle != 0 || input.turn != 0)) center();
        const int count = static_cast<int>(std::ceil(dt * 75));
        const double tick = dt / count;
        for (int i = 0; i < count; ++i)
        {
            hold = (std::max)(0., hold - tick);
            if (ride) drive(tick, input, canMove);
            else walk(tick, input, canMove);
            if (ride && autoCenter && !inspecting() && hold == 0 && std::abs(speed) > .65)
            {
                orbit *= std::exp(-tick * 5.15);
                tilt *= std::exp(-tick * 4.1);
            }
        }
    }

    // Call once per displayed frame after step(). blocked(east,north,radius)
    // tests only masonry and high obstacles so curbs never move the camera.
    template<class Blocked>
    Camera camera(double dt, Blocked&& blocked)
    {
        const bool first = mode == 1 || inspecting();
        const bool top = !first && mode == 2;
        const bool snap = cut || lastMode != mode || lastRear != rear ||
                          std::hypot(x - lastX, y - lastY) > 5;
        cut = false;
        lastX = x;
        lastY = y;
        lastMode = mode;
        lastRear = rear;
        dt = std::clamp(dt, 0., .14);
        // In a slide the driver looks where the car is going, not at its nose.
        const double drift = car && speed > 4 ? .42 * std::atan2(slide, speed) : 0.;
        const double base = ride ? yaw + drift : walkEye;
        const double rate = (top ? 8.5 : car ? 10.5 : 12.5) * follow;
        // Only chassis rotation is damped. Mouse movement is immediate.
        if (first || !ride || snap) bearing = base;
        else bearing = angle(bearing + angle(base - bearing) * ease(rate, dt));
        const double paceTarget = (std::min)(1., std::abs(speed) / (car ? 27. : 17.4));
        pace += (paceTarget - pace) * (snap ? 1. : ease(3.5, dt));
        lens += (std::clamp(zoom, .66, 1.72) - lens) * (snap ? 1. : ease(13, dt));
        eye = angle(bearing + orbit + (rear ? std::numbers::pi : 0.) - (rear && inspecting() ? pinBack : 0.));
        const double sn = std::sin(eye), cs = std::cos(eye);
        if (first)
        {
            const double offset = inspecting() ? .25 : 0.;
            const double height = inspecting() ? 2.43 : car ? 1.58 : ride ? 1.67 : 1.73;
            const double fov = !inspecting() ? (ride ? 64. : 66.) : pinFov;
            const double pitch = tilt + (inspecting() ? pinPitch : -.062);
            return {x + offset * sn, y + offset * cs, height, eye, std::clamp(pitch, -1.25, 1.34),
                    fov * (std::min)(1.3, lens), true};
        }
        if (top)
        {
            const double depth = 15 * lens, height = 35 * lens;
            return {x - depth * sn, y - depth * cs, height, eye,
                    std::atan2(.6 - height, depth + 4), 54, false};
        }
        const double anchor = car ? 1. : ride ? 1.08 : 1.17;
        const double rest = car ? 8.05 : ride ? 5.68 : 3.96;
        const double arm = (rest + pace * (car ? .85 : .59)) * lens;
        const double elevation = std::clamp((car ? .365 : ride ? .345 : .285) - tilt, -.06, 1.18);
        const double distance = arm * std::cos(elevation);
        double limit = distance;
        for (double d = .18; d < distance + .17; d += .16)
        {
            if (blocked(x - d * sn, y - d * cs, .24))
            {
                limit = (std::max)(.07, d - .22);
                break;
            }
        }
        // Retract before the lens clips the wall and ease back into place.
        const double release = clearance + (1. - clearance) * ease(4.6, dt);
        clearance = snap ? limit / distance : (std::min)(limit / distance, release);
        const double reach = distance * clearance;
        const double close = std::clamp(1. - reach / (car ? 3.85 : 2.27), 0., 1.);
        const double h = anchor + std::tan(elevation) * reach + .84 * close;
        const double down = (std::min)(elevation + .42, std::atan2(h - anchor, reach));
        return {x - sn * reach, y - cs * reach, h, eye, (car ? .154 : .168) + close * .075 - down,
                (ride ? 58. : 61.) + pace * 2.3, reach < (car ? carLength * .54 : ride ? 1.04 : .55)};
    }

private:
    double pedal = 0, stopping = 0, reverseWait = 0, hold = 0, shifting = 0;
    double walkEye = 0, walkX = 0, walkY = 0;
    double bearing = 0, pace = 0, lens = 1, clearance = 1, lastX = 0, lastY = 0;
    int pin = 0, lastMode = -1;
    double pinPitch = 0., pinFov = 60., pinBack = 0.;
    bool cut = true, lastRear = false;

    static double ease(double rate, double dt) { return -std::expm1(-rate * dt); }
    static double angle(double a) { return std::atan2(std::sin(a), std::cos(a)); }
    static double slow(double v, double amount)
    {
        return std::copysign((std::max)(0., std::abs(v) - amount), v);
    }

    template<class CanMove>
    void walk(double dt, Input input, CanMove& canMove)
    {
        const double stride = (input.stop ? 0. : input.sprint ? (strafe ? 3.4 : 6.1) : 1.72) /
            (std::max)(1., std::hypot(input.turn, input.throttle));
        const double dir = walkEye + (rear ? std::numbers::pi : 0.);
        const double sn = std::sin(dir), cs = std::cos(dir);
        // Body mass: a sprint builds up over about half a second and a stop
        // is quicker; in the air the legs hardly change the course.
        const bool moving = input.turn != 0 || input.throttle != 0;
        wish = moving ? stride * (std::min)(1., std::hypot(input.turn, input.throttle)) : 0.;
        const double gain = ease(air ? 1.4 : moving ? (input.sprint ? 4.4 : 8.) : footBrake, dt);
        walkX += ((input.turn * cs + input.throttle * sn) * stride - walkX) * gain;
        walkY += ((input.throttle * cs - input.turn * sn) * stride - walkY) * gain;
        speed = std::hypot(walkX, walkY);
        if (speed <= .07) return;
        // The body turns to where it goes, or keeps the camera's way when strafing.
        const double face = strafe ? eye : std::atan2(walkX, walkY);
        yaw = angle(yaw + angle(face - yaw) * ease(strafe ? 16 : 12, dt));
        const double dx = walkX * dt, dy = walkY * dt;
        if (canMove(x + dx, y + dy, yaw))
        {
            x += dx;
            y += dy;
        }
        else
        {
            if (canMove(x + dx, y, yaw)) x += dx;
            else walkX = 0;
            if (canMove(x, y + dy, yaw)) y += dy;
            else walkY = 0;
            speed = std::hypot(walkX, walkY);
        }
    }

    template<class CanMove>
    void drive(double dt, Input input, CanMove& canMove)
    {
        const double velocity = std::abs(speed);
        const double rolling = (std::min)(1., velocity / 18.);
        const bool returning = steer * input.turn < 0 || input.turn == 0;
        const double rate = returning ? (input.turn != 0 ? 16. : 10.8)
                                      : steering / ((car ? .238 : .207) + .102 * rolling);
        steer += std::clamp(input.turn - steer, -rate * dt, rate * dt);
        const double linear = steer * (.49 + .51 * std::abs(steer));

        if (input.stop || input.throttle >= 0) reverseWait = 0;
        else if (speed > 0) reverseWait = .24;
        else reverseWait = (std::max)(0., reverseWait - dt);
        brake = input.stop || input.throttle * speed < 0 || reverseWait > 0;
        pedal += ((brake ? 0. : input.throttle) - pedal) * ease(input.throttle != 0 && !brake ? 7.4 : 17., dt);
        stopping += ((brake ? 1. : 0.) - stopping) * ease(input.stop ? 23 : 16, dt);
        if (std::abs(pedal) < .002) pedal = 0;

        if (car)
        {
            // Tyre forces are stiff: a few finer steps inside this one.
            constexpr int fine = 4;
            for (int i = 0; i < fine; ++i) tyres(dt / fine, input, linear);
            shift(dt, pedal);
        }
        else
        {
            const double before = speed;
            if (!brake) speed += dt * pedal * (pedal > 0 ? 5.45 : 3.4);
            const double loss = brake ? stopping * (input.stop ? 14.6 : 9.5)
                                      : (1 - std::abs(pedal)) * 1.47 + .016 * speed * speed;
            speed = std::clamp(slow(speed, loss * dt), -3.1, 17.4);
            // Two wheels turn by leaning, as far as the tyres hold.
            const double wanted = linear * std::tanh(speed / 2.82) * 1.71 / (1. + .00345 * velocity * velocity);
            const double most = 8.2 * grip / (std::max)(1., velocity);
            spin = most * std::tanh(wanted / most);
            slide = 0;
            surge += ((speed - before) / dt - surge) * ease(12, dt);
            sway = speed * spin;
            // Bars far over when crawling, barely off centre at speed.
            road += (linear * .56 / (1. + .055 * speed * speed) - road) * ease(14, dt);
            lean += (std::clamp(std::atan(sway / 9.81), -.72, .72) - lean) * ease(7.5, dt);
        }
        if (brake && speed == 0) pedal = 0;
        if (speed == 0 && slide == 0 && spin == 0) return;
        const double heading = spin == 0 ? yaw : angle(yaw + spin * dt);
        const double course = heading + (slide == 0 ? 0. : std::atan2(slide, speed));
        const double distance = (slide == 0 ? speed : std::hypot(speed, slide)) * dt;
        auto attempt = [&](double deflection)
        {
            const double travel = distance * std::cos(deflection);
            const double px = x + travel * std::sin(course + deflection);
            const double py = y + travel * std::cos(course + deflection);
            if (!canMove(px, py, heading)) return false;
            x = px;
            y = py;
            yaw = heading;
            return true;
        };
        if (attempt(0)) return;
        // A grazing hit may slide along the surface, but a head-on hit stops.
        constexpr double offsets[] = {.105, .26, .49, .76};
        for (double offset : offsets)
        {
            if (attempt(offset) || attempt(-offset))
            {
                speed *= std::exp(-dt * offset * 4.4);
                slide *= std::exp(-dt * 14);
                spin *= std::exp(-dt * 9);
                return;
            }
        }
        speed = pedal = slide = spin = 0;
        brake = true;
    }

    // A car on four tyres seen as two axles. Forces are per unit of mass. Each
    // axle holds at most its share of the weight times the grip, and what the
    // engine or the brakes take of that is missing sideways. Weight moves to
    // the back under power and to the front under braking.
    void tyres(double dt, const Input& input, double linear)
    {
        constexpr double g = 9.81, centre = .5;
        const double base = carLength * .59;
        const double share = drivetrain == 0 ? .59 : .52; // of the weight on the front axle at rest
        const double fore = base * (1 - share), aft = base * share;
        const double velocity = std::abs(speed), total = std::hypot(speed, slide);
        const double transfer = std::clamp(surge * centre / base, -.3 * g, .3 * g);
        const double limit[2] = {grip * (g * share - transfer), 1.1 * grip * (g * (1 - share) + transfer)};

        // Full lock when parking, and at speed just past the angle at which the
        // front tyres hold best. In a slide the wheel turns into it by itself,
        // as a driver's hands would.
        const double most = (std::min)(1., (base * g * grip / (std::max)(1., velocity * velocity) + .14) / carTurn);
        double wheel = linear * carTurn * most * (1. - .24 * damage);
        if (speed > 3) wheel += .72 * std::atan2(slide - aft * spin, speed);
        wheel = std::clamp(wheel, -carTurn, carTurn);
        road += (wheel - road) * ease(22, dt);
        const double sn = std::sin(wheel), cs = std::cos(wheel);

        // Along the car: engine or brakes on each axle, positive forward.
        double drive[2] = {}, stop = 0;
        const bool locked = input.stop && total > .4;
        if (brake)
        {
            // Brakes only ever slow it down: nothing at rest, forward in reverse.
            const double way = speed > 0 ? 1. : speed < 0 ? -1. : 0.;
            const double force = way * carBrake * (1. - .21 * damage) * stopping;
            // The hand brake locks the rear wheels and only leans on the front ones.
            drive[0] = -(input.stop ? .42 : .64) * force;
            drive[1] = input.stop ? 0. : -.36 * force;
            if (input.stop && !locked) stop = std::abs(force);
        }
        else
        {
            const double top = carTop * (1. - .65 * damage), fraction = velocity / top;
            const double power = pedal > 0 ? carAccel * (1. - .74 * damage) * (1 - .55 * fraction * fraction) *
                                             (shifting > 0 ? .12 : 1.) * (velocity > top ? 0. : 1.) : 3.85;
            const double part = drivetrain == 0 ? 1. : drivetrain == 1 ? 0. : .5;
            drive[0] = pedal * power * part;
            drive[1] = pedal * power * (1 - part);
            stop = (1. - std::abs(pedal)) * (.88 + .0042 * velocity * velocity);
        }
        stop += (1. - grip) * 1.9; // soft ground drags at the wheels
        double side[2] = {};
        for (int i = 0; i < 2; ++i)
        {
            const double across = i ? slide - aft * spin : slide + fore * spin;
            const double along = i ? speed : speed * cs + across * sn;
            const double cross = i ? across : across * cs - speed * sn;
            const double slip = std::atan2(cross, std::abs(along) + .6);
            const double asked = std::abs(drive[i]) / (std::max)(.1, limit[i]);
            double over = std::clamp((std::abs(slip) - .15) / .22, 0., 1.);
            if (asked > .96)
            {
                // Spinning or locked wheels give a little less than rolling ones.
                over = (std::max)(over, std::clamp((asked - .96) * 2.5, 0., 1.));
                drive[i] *= .93 / asked;
            }
            // Power costs less side grip than braking does: these engines pull
            // harder than the real ones, and the tail should stay in hand.
            const double left = std::sqrt((std::max)(.05, 1. - std::pow((std::min)(1., asked * (brake ? 1. : .62)), 2)));
            side[i] = -limit[i] * left * std::sin(1.35 * std::atan(12.5 * slip));
            if (i && locked)
            {
                const double drag = (std::max)(.4, std::hypot(speed, across));
                drive[i] = -.74 * limit[i] * speed / drag;
                side[i] = -.74 * limit[i] * across / drag;
                over = 1;
            }
            const double shown = over * std::clamp((total - 2.) / 3., 0., 1.);
            skid[i] += (shown - skid[i]) * ease(18, dt);
        }
        const double pull = side[0] * cs + drive[0] * sn;
        const double ahead = drive[0] * cs + drive[1] - side[0] * sn, right = pull + side[1];
        const bool forward = speed > 0, backward = speed < 0;
        speed += (ahead + slide * spin) * dt;
        if (brake && ((forward && speed < 0) || (backward && speed > 0))) speed = 0;
        speed = (std::max)(slow(speed, stop * dt), -6.6);
        slide += (right - speed * spin) * dt;
        spin += (fore * pull - aft * side[1]) / (1.18 * fore * aft) * dt;

        // Walking pace and below: the wheels simply roll where they point.
        const double crawl = 1. - std::clamp((total - 1.2) / 2.6, 0., 1.);
        if (crawl > 0)
        {
            const double rate = speed * std::tan(wheel) / base, settle = crawl * ease(26, dt);
            spin += (rate - spin) * settle;
            slide += (aft * rate - slide) * settle;
            if (speed == 0 && std::abs(slide) < .04 && std::abs(spin) < .03) slide = spin = 0;
        }
        surge += (ahead - (velocity > .05 ? std::copysign(stop, speed) : 0.) - surge) * ease(13, dt);
        sway += (right - sway) * ease(13, dt);
        if (speed == 0) surge *= std::exp(-9 * dt);
    }

    // Four gears by themselves: later under full throttle, down for a kick.
    void shift(double dt, double throttle)
    {
        constexpr double red[] = {.30, .52, .77, 1.06}; // road speed at the red line, of the top speed
        const double share = std::abs(speed) / carTop, foot = (std::max)(0., throttle);
        shifting = (std::max)(0., shifting - dt);
        if (speed <= .5) gear = 1;
        else if (shifting == 0)
        {
            if (gear < 4 && share / red[gear-1] > .60 + .32 * foot) { ++gear; shifting = .24; }
            else if (gear > 1 && share / red[gear-2] < .40 + .28 * foot) { --gear; shifting = .16; }
        }
        const double turning = speed < 0 ? share / .2 : share / red[gear-1];
        const double slip = gear == 1 ? .34 * std::abs(throttle) : 0.; // the clutch while setting off
        const double free = skid[drivetrain == 0 ? 0 : 1] * foot * .25;
        const double target = 850 + 4950 * std::clamp((std::max)(turning, slip) + free, 0., 1.05);
        rpm += (target - rpm) * ease(shifting > 0 ? 8 : 15, dt);
    }
};
}
