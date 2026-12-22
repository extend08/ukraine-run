#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <numbers>
#include <utility>
#include <vector>

namespace Dnipro
{
// All positions and sizes are metres in east/north order, including hulls.
struct Point { double X, Y; };
struct Mark { double x, y, radius; };

inline constexpr Mark TourStart{1785.48, 589.73, 6};
inline constexpr double TourYaw = (90. - 197.) * std::numbers::pi / 180.;
inline constexpr std::array<Mark, 17> Tour{{
    {1767.1, 583.4, 5.4}, {1770.16, 571.76, 5.3}, {1746.6, 563.41, 7},
    {1676.6, 542.2, 8}, {1564.22, 509.57, 11}, {1477.72, 485.63, 9},
    {1452.41, 478.85, 8}, {1411., 466.7, 10}, {1328.58, 444.78, 8},
    {1359.95, 334.33, 8}, {1435.23, 354.13, 10}, {1583.68, 397.71, 11},
    {1731., 440.3, 10}, {1799.94, 464.4, 8}, {1770.16, 571.76, 8},
    {1766.85, 583.46, 5}, TourStart
}};

// Pins are one-based in the map UI. Survey bearings in the tables are
// counterclockwise from east. Convert them to clockwise yaw from north.
inline constexpr double mapYaw(double degrees)
{
    return (90. - degrees) * std::numbers::pi / 180.;
}

inline constexpr bool scenicPin(int pin)
{
    return pin == 2 || pin == 9 || (pin >= 16 && pin <= 42 && pin != 18);
}

inline constexpr double scenicYaw(int pin)
{
    constexpr std::array<double, 42> angles{{
        7, 24, 181, 106.3, 286.9, 121, 0, 20, 137, 22, 10, 180, 16, 28, 74,
        277, 286, 195.5, 16.6, 16, 354, 195, 138, 100, 22, 94, 94, 280, 262,
        247, 15, 106, 153, 42, 113.5, 176, 147, 197, 60, 228, 126, 326
    }};
    return pin >= 1 && pin <= static_cast<int>(angles.size()) ?
        mapYaw(angles[static_cast<std::size_t>(pin - 1)]) : 0.;
}

inline constexpr double departureYaw(int pin)
{
    switch (pin)
    {
    case 2: return mapYaw(12.3);
    case 9: case 21: case 26: case 27: case 31: case 39: return mapYaw(106);
    case 16: return mapYaw(199.7);
    case 17: case 23: case 24: case 25: case 32: return mapYaw(16);
    case 28: case 29: case 30: case 40: case 41: return mapYaw(196);
    case 33: return mapYaw(195);
    case 34: case 35: return mapYaw(17);
    case 36: return mapYaw(197);
    case 37: return mapYaw(211);
    case 38: return mapYaw(200);
    case 42: return mapYaw(15);
    default: return scenicYaw(pin);
    }
}

class RoadRules
{
    // The playable rectangle in map metres: the original 2240 m square widened
    // west to the Sotsmisto market and north past Rozarii to the Pivdenna stop.
    static constexpr double MinX = -560., MinY = 0., MaxX = 2240., MaxY = 2800.;
    static constexpr double CellWidth = 45.;
    static constexpr int Side = 63;

    struct Polygon
    {
        std::vector<Point> points;
        double minX = 1.e9, minY = 1.e9, maxX = -1.e9, maxY = -1.e9;
        bool solid = true, camera = true;

        bool overlaps(double x, double y, double radius) const
        {
            if (x < minX-radius || x > maxX+radius || y < minY-radius || y > maxY+radius)
                return false;
            // A circle intersects a polygon when its centre is inside, or
            // when its nearest point on one of the edges is within radius.
            bool inside = false;
            Point a = points.back();
            for (const Point b : points)
            {
                const double dx = b.X-a.X, dy = b.Y-a.Y;
                const double u = x-a.X, v = y-a.Y;
                if ((a.Y > y) != (b.Y > y) && u < dx*v/dy) inside = !inside;
                const double len2 = dx*dx + dy*dy;
                const double t = len2 > 0 ? std::clamp((dx*u+dy*v)/len2, 0., 1.) : 0.;
                if ((u-dx*t)*(u-dx*t) + (v-dy*t)*(v-dy*t) < radius*radius) return true;
                a = b;
            }
            return inside;
        }
    };

    std::vector<Polygon> polygons;
    std::vector<std::vector<std::size_t>> cells;

    static int cellX(double x)
    {
        return (std::min)(Side-1, static_cast<int>((std::clamp(x, MinX, MaxX) - MinX) / CellWidth));
    }
    static int cellY(double y)
    {
        return (std::min)(Side-1, static_cast<int>((std::clamp(y, MinY, MaxY) - MinY) / CellWidth));
    }

public:
    RoadRules() : cells(Side * Side) {}

    void clear()
    {
        polygons.clear();
        for (auto& bucket : cells) bucket.clear();
    }

    // Buildings default to both layers. Water and low props are solid only.
    // Use (false,true) for roof overhangs that only stop the chase camera.
    void add(std::vector<Point> points, bool solid = true, bool camera = true)
    {
        if (points.size() < 3 || (!solid && !camera)) return;
        Polygon p;
        p.solid = solid;
        p.camera = camera;
        for (Point pt : points)
        {
            if (!std::isfinite(pt.X) || !std::isfinite(pt.Y)) return;
            p.minX = (std::min)(p.minX, pt.X);
            p.minY = (std::min)(p.minY, pt.Y);
            p.maxX = (std::max)(p.maxX, pt.X);
            p.maxY = (std::max)(p.maxY, pt.Y);
        }
        for (int i = cellX(p.minX); i <= cellX(p.maxX); ++i)
            for (int j = cellY(p.minY); j <= cellY(p.maxY); ++j)
                cells[j*Side + i].push_back(polygons.size());
        p.points = std::move(points);
        polygons.push_back(std::move(p));
    }

    bool blocked(double x, double y, double radius, bool cameraOnly = false) const
    {
        const double margin = 2. + radius;
        if (!(radius >= 0 && x >= MinX+margin && y >= MinY+margin && x <= MaxX-margin && y <= MaxY-margin))
            return true;
        for (int i = cellX(x-radius); i <= cellX(x+radius); ++i)
        {
            for (int j = cellY(y-radius); j <= cellY(y+radius); ++j)
            {
                for (const auto id : cells[j*Side + i])
                {
                    const Polygon& p = polygons[id];
                    if ((cameraOnly ? p.camera : p.solid) && p.overlaps(x, y, radius)) return true;
                }
            }
        }
        return false;
    }

    // Parked vehicles can move, so they are queried separately from the grid.
    static bool touches(double x, double y, double radius, double carX, double carY,
                        double carYaw, double width, double length)
    {
        const double dx = x-carX, dy = y-carY;
        if (std::abs(dx) > length+radius || std::abs(dy) > length+radius) return false;
        const double sn = std::sin(carYaw), cs = std::cos(carYaw);
        const double u = (std::max)(0., std::abs(cs*dx-sn*dy) - width*.5);
        const double v = (std::max)(0., std::abs(sn*dx+cs*dy) - length*.5);
        return u*u + v*v < radius*radius;
    }

    // Five overlapping circles cover the car nose, doors and rear bumper.
    // Supply a combined static + dynamic obstacle predicate excluding self.
    template<class Blocked>
    static bool hullClear(double x, double y, double yaw, double width, double length, Blocked&& occupied)
    {
        const double radius = width*.5;
        const double reach = (std::max)(0., length*.5 - radius*.81);
        const double sn = std::sin(yaw), cs = std::cos(yaw);
        for (int i = -2; i <= 2; ++i)
        {
            const double offset = i*reach*.5;
            if (occupied(x + sn*offset, y + cs*offset, radius)) return false;
        }
        return true;
    }
};
}
