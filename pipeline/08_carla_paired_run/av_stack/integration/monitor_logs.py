"""Input files of the pipeline's 09 Monitor (pipeline/09_monitor/monitor.py), written by the PDM agent.

The monitor's loader (load_av_stack_run) reads, joined on t:
  steps.jsonl          t, vx, vy, yaw_rate, e_y_lane, e_psi            (vehicle state, controller errors)
  behavior.jsonl       t, active_controller, supervisor_reason, fault_injected
  monitor_probe.jsonl  intended-lane offset / heading / width, a_y, bounding box (ground truth),
                       lead_distance_m / lead_rel_speed_mps / lead_ttc_s / lead_actor_id (onset-risk, see LeadTracker)
  collisions.json      [{t, other}]   summary.json  {supervisor: {safe_stop}, meta}

The probe follows the team's av_stack_probe.MonitorProbe: it only reads simulator state and
measures against the INTENDED lane (the route fixed at the start), not the nearest lane, so a
car that has drifted into the next lane does not look centred again. One change: the closest
route segment is searched in a window around the previous one, because Bench2Drive routes can
pass the same place twice.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

# Route segments (1 m) searched around the previous match; 20 m per 50 ms tick is far above any
# real speed, and a short window cannot jump to a later pass of the same road.
SEARCH_BEHIND, SEARCH_AHEAD = 5, 20

# onset-risk lead vehicle: other vehicles whose centre projects onto the intended route between the ego and
# LEAD_RANGE_M ahead, within LEAD_LANE_MARGIN_M of half the lane width from the route centre line and within
# LEAD_MAX_DZ_M in height (bridges). The vehicle list is refreshed every LEAD_REFRESH_TICKS ticks (positions every tick).
LEAD_RANGE_M, LEAD_LANE_MARGIN_M, LEAD_MAX_DZ_M, LEAD_REFRESH_TICKS = 50.0, 0.25, 4.0, 10
LEAD_NONE = {'lead_distance_m': None, 'lead_rel_speed_mps': None, 'lead_ttc_s': None, 'lead_actor_id': None}


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


class LeadTracker:
    """Nearest vehicle ahead on the intended route (onset-risk lead_close onset event).

    Uses only CARLA 0.9.15 client calls: world.get_actors().filter('vehicle.*'), actor.id / get_location() /
    get_velocity() / bounding_box. Gap = route distance between the two centres minus both half lengths (bumper to
    bumper, >= 0). lead_rel_speed_mps = v_lead - v_ego, both along the route direction (negative = closing);
    lead_ttc_s = gap / closing speed when closing faster than 0.1 m/s, else None. Any exception -> all None, the run
    continues."""

    def __init__(self, world, vehicle, x, y, width):
        self.world, self.vehicle = world, vehicle
        self.x, self.y, self.width = x, y, width
        self.dx, self.dy = np.diff(x), np.diff(y)
        self.seg = np.maximum(np.hypot(self.dx, self.dy), 1e-6)
        self.cum = np.concatenate(([0.], np.cumsum(self.seg)))
        self.others, self.tick, self.errors = [], 0, 0

    def _refresh(self):
        ego = self.vehicle.id
        self.others = [a for a in self.world.get_actors().filter('vehicle.*') if a.id != ego]

    def measure(self, i, frac, px, py, pz, ego_half_l):
        if self.world is None:
            return dict(LEAD_NONE)
        try:
            if self.tick % LEAD_REFRESH_TICKS == 0:
                self._refresh()
            self.tick += 1
            s_ego = self.cum[i] + frac * self.seg[i]
            lo = i
            hi = min(len(self.dx), int(np.searchsorted(self.cum, s_ego + LEAD_RANGE_M + 10.)) + 1)
            x0, y0, dx, dy = self.x[lo:hi], self.y[lo:hi], self.dx[lo:hi], self.dy[lo:hi]
            l2 = self.seg[lo:hi] ** 2
            best = None
            for a in self.others:
                loc = a.get_location()
                ox, oy = loc.x, -loc.y
                if (ox - px) ** 2 + (oy - py) ** 2 > (LEAD_RANGE_M + 10.) ** 2 or abs(loc.z - pz) > LEAD_MAX_DZ_M:
                    continue
                u = np.clip(((ox - x0) * dx + (oy - y0) * dy) / l2, 0., 1.)
                qx, qy = x0 + u * dx, y0 + u * dy
                j = int(np.argmin((ox - qx) ** 2 + (oy - qy) ** 2))
                k = lo + j
                lateral = math.hypot(ox - qx[j], oy - qy[j])
                half = .5 * (self.width[k] if np.isfinite(self.width[k]) else 3.5)
                s_other = self.cum[k] + u[j] * self.seg[k]
                if lateral > half + LEAD_LANE_MARGIN_M or s_other <= s_ego:
                    continue
                gap = max(0., s_other - s_ego - ego_half_l - float(a.bounding_box.extent.x))
                if gap > LEAD_RANGE_M or (best is not None and gap >= best[0]):
                    continue
                best = (gap, a, k)
            if best is None:
                return dict(LEAD_NONE)
            gap, a, k = best
            ux, uy = self.dx[k] / self.seg[k], self.dy[k] / self.seg[k]
            vl, ve = a.get_velocity(), self.vehicle.get_velocity()   # CARLA frame: flip y like the positions
            rel = (vl.x * ux - vl.y * uy) - (ve.x * ux - ve.y * uy)
            return {'lead_distance_m': round(gap, 3), 'lead_rel_speed_mps': round(rel, 3),
                    'lead_ttc_s': round(gap / -rel, 3) if -rel > .1 else None, 'lead_actor_id': int(a.id)}
        except Exception:
            self.errors += 1
            return dict(LEAD_NONE)


class MonitorProbe:
    def __init__(self, world_map, vehicle, lane_x, lane_y, out_path, lane_type=None, world=None):
        self.vehicle = vehicle
        self.map = world_map
        self.lane_type = lane_type
        self.x = np.asarray(lane_x, float)
        self.y = np.asarray(lane_y, float)  # right-handed
        self.dx, self.dy = np.diff(self.x), np.diff(self.y)
        self.l2 = np.maximum(self.dx**2 + self.dy**2, 1e-12)
        self.yaw = np.arctan2(self.dy, self.dx)
        self.width, self.lane_key = [], []
        for xi, yi in zip(self.x[:-1], self.y[:-1]):
            wp = self._waypoint(xi, -yi)
            self.width.append(float(wp.lane_width) if wp is not None else float('nan'))
            self.lane_key.append(None if wp is None else (wp.road_id, wp.lane_id))
        self.width = np.asarray(self.width)
        ext = vehicle.bounding_box.extent  # half sizes [m]
        self.half_l, self.half_w = float(ext.x), float(ext.y)
        self.index = None  # first tick: whole route
        self.lead = LeadTracker(world, vehicle, self.x, self.y, self.width)
        self.fh = open(out_path, 'w', encoding='utf-8')

    def _waypoint(self, x_carla, y_carla):
        loc = type(self.vehicle.get_transform().location)(x_carla, y_carla, 0.0)
        kw = {'project_to_road': True}
        if self.lane_type is not None:
            kw['lane_type'] = self.lane_type
        try:
            return self.map.get_waypoint(loc, **kw)
        except Exception:
            return None

    def record(self, t: float, fault_effective: bool | None = None):
        tf = self.vehicle.get_transform()
        px, py = tf.location.x, -tf.location.y
        yaw = -math.radians(tf.rotation.yaw)
        lo, hi = (0, len(self.dx)) if self.index is None else             (max(0, self.index - SEARCH_BEHIND), min(len(self.dx), self.index + SEARCH_AHEAD))
        x0, y0, dx, dy = self.x[lo:hi], self.y[lo:hi], self.dx[lo:hi], self.dy[lo:hi]
        a = np.clip(((px - x0) * dx + (py - y0) * dy) / self.l2[lo:hi], 0.0, 1.0)
        qx, qy = x0 + a * dx, y0 + a * dy
        j = int(np.argmin((px - qx) ** 2 + (py - qy) ** 2))
        i = self.index = lo + j
        lane_yaw = float(self.yaw[i])
        offset = -math.sin(lane_yaw) * (px - qx[j]) + math.cos(lane_yaw) * (py - qy[j])
        acc = self.vehicle.get_acceleration()  # world frame, left-handed [m/s^2]
        aX, aY = acc.x, -acc.y
        ay = -math.sin(yaw) * aX + math.cos(yaw) * aY
        wp_now = self._waypoint(tf.location.x, tf.location.y)
        now_key = None if wp_now is None else (wp_now.road_id, wp_now.lane_id)
        row = {
            't': round(float(t), 4),
            'lane_offset_m': offset,  # signed, left +, reference point = actor origin
            'lane_heading_err_rad': _wrap(yaw - lane_yaw),
            'lane_width_m': float(self.width[i]),
            'intended_lane': self.lane_key[i],
            'map_lane_now': now_key,  # cross-check only (nearest lane)
            'ay_mps2': ay,
            'bbox_half_length_m': self.half_l,
            'bbox_half_width_m': self.half_w,
            'fault_effective': fault_effective,
        }
        row.update(self.lead.measure(i, float(a[j]), px, py, tf.location.z, self.half_l))
        self.fh.write(json.dumps(row) + '\n')

    def close(self):
        self.fh.close()


class MonitorLogs:
    """All monitor input files of one run. route_xy: intended route, CARLA frame, 1 m spacing."""

    def __init__(self, carla, world, vehicle, route_xy, out: Path, meta: dict):
        self.out = Path(out)
        route_xy = np.asarray(route_xy, float)
        self.probe = MonitorProbe(world.get_map(), vehicle, route_xy[:, 0], -route_xy[:, 1],
                                  self.out / 'monitor_probe.jsonl', lane_type=carla.LaneType.Driving,
                                  world=world)
        self.steps = (self.out / 'steps.jsonl').open('w', encoding='utf-8')
        self.behavior = (self.out / 'behavior.jsonl').open('w', encoding='utf-8')
        self.meta = meta
        self.safe_stop = False
        self.collisions = []
        self.t = 0.
        blueprint = world.get_blueprint_library().find('sensor.other.collision')
        self.sensor = world.spawn_actor(blueprint, carla.Transform(), attach_to=vehicle)
        # Sensor callbacks fire during the tick; stamp them with the agent clock of that tick.
        self.sensor.listen(lambda event: self.collisions.append(
            dict(t=round(self.t, 4), other=event.other_actor.type_id)))

    def record(self, t, vx, vy, yaw_rate, e_y, e_psi, active, reason, fault_injected, safe_stop,
               fault_effective=None):
        self.t = t
        key = round(float(t), 4)
        self.steps.write(json.dumps(dict(t=key, vx=vx, vy=vy, yaw_rate=yaw_rate,
                                         e_y_lane=e_y, e_psi=e_psi)) + '\n')
        self.behavior.write(json.dumps(dict(t=key, active_controller=active, supervisor_reason=reason,
                                            fault_injected=bool(fault_injected),
                                            fault_effective=fault_effective)) + '\n')
        self.probe.record(t, fault_effective)
        self.safe_stop = self.safe_stop or bool(safe_stop)

    def close(self):
        if self.sensor is not None:
            self.sensor.stop()
            self.sensor.destroy()
            self.sensor = None
        for fh in (self.steps, self.behavior):
            fh.close()
        self.probe.close()
        (self.out / 'collisions.json').write_text(json.dumps(self.collisions), encoding='utf-8')
        (self.out / 'summary.json').write_text(json.dumps(dict(
            supervisor=dict(safe_stop=self.safe_stop), meta=self.meta), indent=2), encoding='utf-8')
