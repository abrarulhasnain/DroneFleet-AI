import { Brain, Route, BatteryCharging, ListChecks, TriangleAlert } from "lucide-react";

function Card({ icon: Icon, title, children }) {
  return (
    <div className="rounded-lg border border-edge bg-raised/50 p-4">
      <p className="mb-2 flex items-center gap-2 text-sm font-semibold text-ink">
        <Icon size={15} className="text-accent" />
        {title}
      </p>
      <div className="space-y-2 text-[13px] leading-relaxed text-mute">{children}</div>
    </div>
  );
}

const Code = ({ children }) => (
  <code className="rounded bg-canvas px-1.5 py-0.5 font-mono text-[12px] text-accent">
    {children}
  </code>
);

export default function HowItWorks() {
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h2 className="text-base font-semibold text-ink">How this system works</h2>
        <p className="text-sm text-faint">
          The whole project is a simulation. The data is synthetic, and no real drones or patients are involved.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <Card icon={ListChecks} title="1. The flow">
          <p>
            <b className="text-ink">Initialize</b> creates a new simulation. <b className="text-ink">Optimize</b>{" "}
            assigns orders to drones, and <b className="text-ink">Start</b> runs the simulation.
          </p>
          <p>
            The frontend asks the backend "what changed?" every second (polling) and moves the drones on the map.
          </p>
        </Card>

        <Card icon={Brain} title="2. CSP + Backtracking (which drone takes which order)">
          <p>
            This is a puzzle. Every order needs a drone, but no <b className="text-ink">rule</b> may be broken:
          </p>
          <ul className="list-disc space-y-1 pl-5">
            <li>the drone is available and has no mission running</li>
            <li>the package is not heavier than the drone's payload limit</li>
            <li>the battery covers the trip there and back, and a reserve is left</li>
            <li>the delivery arrives before the deadline</li>
            <li>trips of one drone never overlap, and an order is never assigned twice</li>
          </ul>
          <p>
            Backtracking picks an order, tries a drone, and moves on. If it gets stuck later, it steps back and tries
            another drone. <span className="text-bad">Critical</span> orders come first, then{" "}
            <span className="text-warn">urgent</span>, then normal.
          </p>
        </Card>

        <Card icon={Route} title="3. A* and UCS (finding the route)">
          <p>
            Both algorithms find the shortest route on the map. <b className="text-ink">UCS</b> always opens the
            cheapest path so far: <Code>f = g</Code>.
          </p>
          <p>
            <b className="text-ink">A*</b> also adds an estimate of the distance left (a straight line to the goal):{" "}
            <Code>f = g + h</Code>. A straight line is never longer than a real route, so A* still finds the optimal
            answer.
          </p>
          <p>
            Both give the same cost, but A* usually looks at fewer nodes. It is not better in every case (see the
            comparison report).
          </p>
        </Card>

        <Card icon={BatteryCharging} title="4. Battery model">
          <p>
            This is an <b className="text-ink">educational estimate</b>, not real drone physics:
          </p>
          <p>
            <Code>energy = distance_km x (2.0 + weight_kg x 0.4)</Code>
          </p>
          <p>
            The drone carries the package on the way out, but not on the way back. A 20% reserve is always kept. After
            each trip the drone recharges to 100% at the depot. One trip carries one order.
          </p>
        </Card>

        <Card icon={TriangleAlert} title="5. Blocking a road, and its limit">
          <p>
            When a road is blocked, active missions and missions that have not started look for a new route (using A*).
            If there is no route, or the battery is too low, the mission fails and the reason is recorded.
          </p>
          <p>
            <b className="text-warn">Limitation:</b> the CSP is not run again after a block, only the routes change, so
            a delivery can become late. Re-running the CSP is future work.
          </p>
        </Card>

        <Card icon={ListChecks} title="6. Where the analytics numbers come from">
          <p>
            Every number comes from a real run, nothing is hard-coded. <b className="text-ink">Planned</b> is what the
            CSP calculated, and <b className="text-ink">Actual</b> is what the simulator measured.
          </p>
          <p>
            Average delivery time means <Code>delivered_at - release_time</Code>. Energy is the sum of battery
            percentage points.
          </p>
        </Card>
      </div>
    </div>
  );
}