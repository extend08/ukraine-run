// From an x64 Native Tools prompt in the repository root:
// cl /nologo /std:c++20 /EHsc /W4 /WX /permissive- /Fo:build\ue-drive.obj /Fe:build\ue-drive.exe tools\unreal\test_drive.cpp
// python tools/unreal/test_route.py build/ue-drive.exe
#include "../../Unreal/UkraineRun/Source/UkraineRun/DriveSim.h"
#include "../../Unreal/UkraineRun/Source/UkraineRun/RoadRules.h"

#ifdef NDEBUG
#error Compile this test with assertions enabled.
#endif
#include <cassert>
#include <cstdio>
#include <iostream>
#include <string_view>
#include <vector>

namespace
{
using namespace Dnipro;
constexpr auto clearPath = [](double, double, double) { return true; };
constexpr auto noWalls = [](double, double, double) { return false; };
constexpr Input gas{1}, reverse{-1}, right{1, 1}, left{1, -1}, hardBrake{0, 0, true};

void advance(DriveSim& s, int frames, Input keys = {}, double dt = 1. / 90)
{
    for (int i = 0; i < frames; ++i) s.step(dt, keys, clearPath);
}

void controls(bool car)
{
    DriveSim s;
    s.car = car;
    s.reset(0, 0, .3);
    advance(s, 90, {0, 1});
    assert(s.yaw == .3 && s.speed == 0 && s.steer == 1);
    advance(s, 11);
    assert(s.steer == 0);
    advance(s, 104, gas);
    advance(s, 5, left);
    const double tap = s.yaw;
    advance(s, 10, gas);
    assert(s.steer == 0 && std::abs(tap-s.yaw) < .01 && std::abs(.3-s.yaw) < .025);
    for (int i = 0; i < 180 && s.speed > 0; ++i) advance(s, 1, reverse);
    assert(s.speed == 0);
    advance(s, 18, reverse);
    assert(s.speed == 0 && s.brake);
    const double stopped = s.yaw;
    advance(s, 45, {-1, 1});
    assert(s.speed < 0 && s.yaw < stopped);
    advance(s, 75, hardBrake);
    assert(s.speed == 0);

    s.reset(0, 0, 0);
    const auto wall = [](double, double y, double) { return y < 6; };
    for (int i = 0; i < 60; ++i) s.step(1. / 15, gas, wall);
    assert(s.y < 6 && s.y > 5.9 && s.speed == 0);
    advance(s, 90, reverse);
    assert(s.y < 5 && s.speed < 0);

    s.reset(0, 0, .21);
    const auto grazing = [](double x, double, double) { return x < 1; };
    for (int i = 0; i < 300; ++i) s.step(1. / 90, gas, grazing);
    assert(s.x < 1 && s.x > .9 && s.y > 10);
}

void walking()
{
    DriveSim s;
    s.ride = false;
    s.reset(0, 0, 0);
    s.look(std::numbers::pi / .006, 0);
    advance(s, 90, gas);
    assert(s.x > 1.47 && s.x < 1.72 && std::abs(s.y) < 1.e-8);
    const double x = s.x;
    advance(s, 90, {0, -1, false, true});
    assert(s.x - x < .5 && s.y > 4.8);
    const Camera c = s.camera(1. / 90, noWalls);
    assert(std::abs(c.yaw - std::numbers::pi / 2) < 1.e-8 && s.eye == c.yaw);
}

Camera course(int hz, bool car)
{
    DriveSim s;
    s.car = car;
    const double dt = 1. / hz;
    const auto length = [&s](Camera c) { return std::hypot(s.x - c.x, s.y - c.y); };
    Camera prior = s.camera(dt, noWalls);
    const double original = length(prior);
    s.speed = car ? 26. : 17.4;
    for (int i = 1; i <= hz; ++i)
    {
        s.yaw = i * dt;
        s.x += dt * s.speed * std::sin(s.yaw);
        s.y += dt * s.speed * std::cos(s.yaw);
        const Camera current = s.camera(dt, noWalls);
        assert(current.fov >= prior.fov && current.fov - prior.fov < .78);
        assert(length(current) > original);
        assert(std::hypot(current.x-prior.x, current.y-prior.y, current.height-prior.height) < (s.speed+13)*dt);
        prior = current;
    }
    assert(prior.yaw < s.yaw && prior.yaw > s.yaw - .105);
    const auto wall = [&s](double x, double y, double r)
    {
        assert(r > .2);
        return std::hypot(x-s.x, y-s.y) > 2.35;
    };
    const double nearWall = length(s.camera(dt, wall));
    const double recover = length(s.camera(dt, noWalls));
    assert(nearWall < 2.35 && recover > nearWall && recover < length(prior)*.73);
    s.rear = true;
    assert(s.camera(dt, noWalls).x > s.x);
    s.center();
    s.look(200, 0);
    const Camera orbit = s.camera(dt, noWalls);
    assert(std::abs(orbit.yaw - s.yaw - .60) < .0001);
    s.wheel(3);
    assert(length(s.camera(dt, noWalls)) < length(orbit));
    assert(s.camera(dt, clearPath).hide);
    s.mode = 1;
    assert(s.camera(dt, noWalls).hide);
    s.mode = 2;
    assert(s.camera(dt, noWalls).height > 20);
    s.reset(1917.5, 666, 0);
    s.inspectAt(17, -1);
    const auto photo = s.camera(dt, noWalls);
    assert(photo.hide && std::abs(photo.yaw+1) < .0001 && std::abs(photo.pitch-.075) < .0001);
    s.step(dt, gas, clearPath);
    assert(!s.inspecting() && s.mode == 2 && s.camera(dt, noWalls).height > 20);
    s.reset(0, 0, std::numbers::pi - .005);
    s.mode = 0;
    s.camera(dt, noWalls);
    s.yaw = -std::numbers::pi + .012;
    assert(std::abs(std::abs(s.camera(dt, noWalls).yaw)-std::numbers::pi) < .01);
    return prior;
}

void parity(bool car)
{
    // Captured in preview/main.js at 90 Hz with an unobstructed course,
    // origin and heading zero, Honda Tact and the 4.13 m VAZ 2105 profile.
    DriveSim s;
    s.car = car;
    s.reset(0, 0, 0);
    advance(s, 180, gas);
    advance(s, 45, right);
    advance(s, 18, left);
    advance(s, 27);
    assert(std::abs(s.x - (car ? 3.09016851215709 : 3.2792842483440747)) < 1.e-8);
    assert(std::abs(s.y - (car ? 20.352476976500995 : 18.993564478399012)) < 1.e-8);
    assert(std::abs(s.yaw - (car ? .35069087121475223 : .420252910563511)) < 1.e-8);
    assert(std::abs(s.speed - (car ? 12.803263930251436 : 10.994977780344064)) < 1.e-8);
}

void collision()
{
    RoadRules map;
    map.add({{45.1, 48}, {52, 48}, {52, 51}, {45.1, 51}, {45.1, 48}});
    assert(map.blocked(44.9, 49, .3));
    assert(!map.blocked(44.7, 49, .3));
    assert(map.blocked(50, 49, .1, true));
    assert(map.blocked(50, 49, .1));
    assert(map.blocked(2.1, 49, .2));
    map.add({{100, 100}, {102, 100}, {102, 102}, {100, 102}}, true, false);
    map.add({{200, 200}, {202, 200}, {202, 202}, {200, 202}}, false, true);
    assert(map.blocked(101, 101, .1) && !map.blocked(101, 101, .1, true));
    assert(!map.blocked(201, 201, .1) && map.blocked(201, 201, .1, true));
    const auto occupied = [&map](double x, double y, double r) { return map.blocked(x, y, r); };
    assert(!RoadRules::hullClear(101, 98, 0, 1.73, 4.23, occupied));
    assert(RoadRules::hullClear(101, 98, mapYaw(0), 1.73, 4.23, occupied));
    assert(RoadRules::touches(98, 101, .29, 100, 101, mapYaw(0), 1.73, 4.23));
    assert(!RoadRules::touches(98, 101, .29, 100, 101, 0, 1.73, 4.23));
    map.clear();
    assert(!map.blocked(50, 49, .1));
}

void mapRoute(std::istream& input)
{
    // Compare native tour constants with the actual browser control points.
    for (const auto& m : Tour)
    {
        double x = 0, y = 0, r = 0;
        input >> x >> y >> r;
        assert(x == m.x && y == m.y && r == m.radius);
    }
    struct Pose { double x, y, bearing; };
    std::vector<Pose> pins;
    for (int i = 1; i <= 42; ++i)
    {
        double x = 0, y = 0, view = 0, lane = 0;
        int scenic = 0;
        input >> x >> y >> view >> lane >> scenic;
        assert(std::abs(scenicYaw(i) - mapYaw(view)) < 1.e-12);
        assert(std::abs(departureYaw(i) - mapYaw(lane)) < 1.e-12);
        assert(scenicPin(i) == (scenic != 0));
        if (i == 2 || i == 16 || i == 17 || i >= 34) pins.push_back({x, y, lane});
    }
    assert(pins.size() == 12);
    RoadRules map;
    int count = 0;
    input >> count;
    assert(count >= 100 && input.good());
    for (int i = 0; i < count; ++i)
    {
        bool solid = false, camera = false;
        int vertices = 0;
        input >> solid >> camera >> vertices;
        assert(vertices >= 3);
        std::vector<Point> points(vertices);
        for (Point& p : points) input >> p.X >> p.Y;
        assert(input.good());
        map.add(std::move(points), solid, camera);
    }
    struct Car { double x, y, yaw, width, length; };
    input >> count;
    assert(count >= 36 && input.good());
    std::vector<Car> cars(count);
    for (auto& c : cars) input >> c.x >> c.y >> c.yaw >> c.width >> c.length;
    assert(input.good());
    const auto occupied = [&](double x, double y, double radius, const Car* self = nullptr)
    {
        if (map.blocked(x, y, radius)) return true;
        for (const auto& c : cars)
            if (&c != self && RoadRules::touches(x, y, radius, c.x, c.y, c.yaw, c.width, c.length)) return true;
        return false;
    };
    for (const auto& c : cars)
    {
        const auto other = [&](double x, double y, double r) { return occupied(x, y, r, &c); };
        assert(RoadRules::hullClear(c.x, c.y, c.yaw, c.width, c.length, other));
    }
    const auto canMove = [&](double x, double y, double) { return !occupied(x, y, .59); };
    const auto cameraBlocked = [&](double x, double y, double r) { return map.blocked(x, y, r, true); };
    constexpr Pose gates[] = {{1851.6,287.45,16}, {1890.62,298.64,196}, {1452.41,478.85,286}};
    for (int hz : {30, 60, 90, 120})
    {
        DriveSim s;
        const double dt = 1. / hz;
        const auto straight = [&](Pose pose, double seconds)
        {
            s.reset(pose.x, pose.y, mapYaw(pose.bearing));
            assert(canMove(s.x, s.y, s.yaw));
            for (int t = 0; t < seconds*hz; ++t) s.step(dt, gas, canMove);
            return std::hypot(s.x-pose.x, s.y-pose.y);
        };
        for (const Pose pose : pins) assert(straight(pose, 2.5) > 11);
        for (const Pose pose : gates) assert(straight(pose, 4.34) > 34);

        // The same keyboard driver as tests/drive.cjs, with no teleport
        // between checkpoints. This test does not simulate moving traffic.
        s.reset(TourStart.x, TourStart.y, TourYaw);
        double metres = 0;
        int stage = 0;
        for (int t = 0; t < hz*220 && stage < 17; ++t)
        {
            const auto& goal = Tour[stage];
            const double x = s.x, y = s.y, d = std::hypot(goal.x-x, goal.y-y);
            if (d < goal.radius) { ++stage; continue; }
            const double a = std::atan2(goal.x-x, goal.y-y)-s.yaw;
            const double turn = std::atan2(std::sin(a), std::cos(a))-.15*s.steer;
            const double target = std::abs(turn) > .62 ? 2.7 : std::min(14., std::sqrt(5*d));
            const Input keys{s.speed < target ? 1. : 0., std::abs(turn) > .02 ? std::copysign(1., turn) : 0.,
                             s.speed > target+.45};
            s.step(dt, keys, canMove);
            const Camera c = s.camera(dt, cameraBlocked);
            assert(!cameraBlocked(c.x, c.y, .05));
            metres += std::hypot(s.x-x, s.y-y);
        }
        assert(stage == 17 && metres > 1100 && metres < 1250);
        std::printf("%d Hz: 12 exits, arch both ways, school rear gate, %d/17 tour, %.2f m\n", hz, stage, metres);
    }
}
}

int main(int argc, char** argv)
{
    walking();
    collision();
    for (const bool car : {false, true})
    {
        parity(car);
        controls(car);
        const auto baseline = course(120, car);
        for (int hz : {30, 60, 90})
        {
            const auto pose = course(hz, car);
            assert(std::abs(pose.yaw - baseline.yaw) < .018);
            assert(std::abs(pose.fov - baseline.fov) < .01);
        }
    }
    std::puts("PASS native movement and browser parity, braking, steering, walking, walls, camera at 30/60/90/120 Hz");
    if (argc == 2 && std::string_view(argv[1]) == "--map") mapRoute(std::cin);
}
