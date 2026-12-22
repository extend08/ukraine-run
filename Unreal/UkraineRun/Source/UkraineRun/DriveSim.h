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

// The same movement, braking and orbit model as preview/main.js and chase.js.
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

    void reset(double east, double north, double heading)
    {
        x = east;
        y = north;
        yaw = heading;
        speed = steer = pedal = stopping = reverseWait = walkX = walkY = 0;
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
    void inspectAt(int oneBasedPin, double viewYaw)
    {
        center();
        pin = oneBasedPin;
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
        const double base = ride ? yaw : walkEye;
        const double rate = (top ? 8.5 : car ? 10.5 : 12.5) * follow;
        // Only chassis rotation is damped. Mouse movement is immediate.
        if (first || !ride || snap) bearing = base;
        else bearing = angle(bearing + angle(base - bearing) * ease(rate, dt));
        const double paceTarget = (std::min)(1., std::abs(speed) / (car ? 27. : 17.4));
        pace += (paceTarget - pace) * (snap ? 1. : ease(3.5, dt));
        lens += (std::clamp(zoom, .66, 1.72) - lens) * (snap ? 1. : ease(13, dt));
        eye = angle(bearing + orbit + (rear ? std::numbers::pi : 0.) - (rear && pin == 19 ? .301 : 0.));
        const double sn = std::sin(eye), cs = std::cos(eye);
        if (first)
        {
            const double offset = inspecting() ? .25 : 0.;
            const double height = inspecting() ? 2.43 : car ? 1.58 : ride ? 1.67 : 1.73;
            const double fov = !inspecting() ? (ride ? 64. : 66.) :
                pin == 21 ? 66. : pin == 20 ? 67. : pin == 19 ? 61. : pin >= 34 ? 69. : 60.;
            const double pitch = tilt + (inspecting() ? scenicPitch(pin) - .109 : -.062);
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
    double pedal = 0, stopping = 0, reverseWait = 0, hold = 0;
    double walkEye = 0, walkX = 0, walkY = 0;
    double bearing = 0, pace = 0, lens = 1, clearance = 1, lastX = 0, lastY = 0;
    int pin = 0, lastMode = -1;
    bool cut = true, lastRear = false;

    static double ease(double rate, double dt) { return -std::expm1(-rate * dt); }
    static double angle(double a) { return std::atan2(std::sin(a), std::cos(a)); }
    static double slow(double v, double amount)
    {
        return std::copysign((std::max)(0., std::abs(v) - amount), v);
    }

    static double scenicPitch(int index)
    {
        // One-based map pins. Keep views at the same angles as the gallery.
        static constexpr double angles[] = {
            0, 0, .235, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
            .033, .184, 0, 0, .285, .425, -.023, .242, .345, .213, .153,
            .266, .097, .131, .161, .152, .2, 0, .34, .428, .28, .48,
            .226, .33, .03, .411, .345
        };
        return index >= 0 && index < static_cast<int>(sizeof(angles) / sizeof(*angles)) ? angles[index] : 0.;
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

        double turn;
        if (car)
        {
            if (brake) speed = slow(speed, dt * carBrake * (1.-.21*damage) * (input.stop ? 1.36 : 1.) * stopping);
            else
            {
                const double top = carTop * (1.-.65*damage);
                const double fraction = velocity / top;
                const double power = pedal > 0 ? carAccel * (1.-.74*damage) * (1 - .55 * fraction * fraction) : 3.85;
                const double loss = (1. - std::abs(pedal)) * (.88 + .0042 * velocity * velocity);
                speed = std::clamp(slow(speed + dt * pedal * power, loss * dt), -6.6, top);
            }
            const double lock = linear * carTurn * (1.-.24*damage) / (1 + .007 * velocity * velocity);
            const double yawRate = speed * std::tan(lock) / (carLength * .59);
            const double grip = (std::min)(1.46, 13.8 / (std::max)(1., velocity));
            turn = grip * std::tanh(yawRate / grip) * dt;
        }
        else
        {
            if (!brake) speed += dt * pedal * (pedal > 0 ? 5.45 : 3.4);
            const double loss = brake ? stopping * (input.stop ? 14.6 : 9.5)
                                      : (1 - std::abs(pedal)) * 1.47 + .016 * speed * speed;
            speed = std::clamp(slow(speed, loss * dt), -3.1, 17.4);
            turn = linear * dt * std::tanh(speed / 2.82) * 1.71 / (1. + .00345 * velocity * velocity);
        }
        if (brake && speed == 0) pedal = 0;
        if (speed == 0) return;
        const double heading = turn == 0 ? yaw : angle(yaw + turn);
        const double distance = speed * dt;
        auto attempt = [&](double deflection)
        {
            const double travel = distance * std::cos(deflection);
            const double px = x + travel * std::sin(heading + deflection);
            const double py = y + travel * std::cos(heading + deflection);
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
                return;
            }
        }
        speed = pedal = 0;
        brake = true;
    }
};
}
