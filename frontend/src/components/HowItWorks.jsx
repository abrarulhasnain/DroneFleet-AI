import { Brain, Route, BatteryCharging, ListChecks, TriangleAlert } from "lucide-react";

function Card({ icon: Icon, title, children }) {
  return (
    <div className="rounded-xl border border-line bg-space/60 p-4">
      <p className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-100">
        <Icon size={16} className="text-glow" />
        {title}
      </p>
      <div className="space-y-2 text-[13px] leading-relaxed text-slate-400">{children}</div>
    </div>
  );
}

const Code = ({ children }) => (
  <code className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[12px] text-cyan-300">
    {children}
  </code>
);

export default function HowItWorks() {
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h2 className="text-lg font-bold text-slate-100">Yeh system kaise kaam karta hai</h2>
        <p className="text-sm text-slate-500">
          Poora project ek simulation hai. Data nakli hai aur koi asli drone ya patient shamil nahi.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <Card icon={ListChecks} title="1. Pura flow">
          <p>
            <b className="text-slate-200">Initialize</b> naya simulation banata hai, phir{" "}
            <b className="text-slate-200">Optimize</b> orders ko drones mein baantta hai, aur{" "}
            <b className="text-slate-200">Start</b> simulation chalata hai.
          </p>
          <p>
            Frontend har 1 second backend se poochta hai "ab kya hua?" (polling), aur drones ko map
            par sarkata hai.
          </p>
        </Card>

        <Card icon={Brain} title="2. CSP + Backtracking (kaun sa order kis drone ko)">
          <p>
            Yeh ek paheli hai. Har order ko ek drone dena hai, lekin <b className="text-slate-200">rules</b>{" "}
            todne nahi:
          </p>
          <ul className="list-disc space-y-1 pl-5">
            <li>drone available ho aur uska koi mission na chal raha ho</li>
            <li>package drone ki payload limit se bhaari na ho</li>
            <li>battery aaney-jaaney ke liye kaafi ho, aur kuch reserve bache</li>
            <li>deadline se pehle pahunche</li>
            <li>ek drone ke trips aapas mein overlap na hon, aur ek order do baar na jaye</li>
          </ul>
          <p>
            Backtracking ek order chun kar ek drone try karta hai. Agar aage jaa kar kaam na bane to
            wapas aata hai aur dusra drone try karta hai. Pehle <b className="text-red-300">critical</b>,
            phir <b className="text-amber-300">urgent</b>, phir normal orders ko tarjeeh milti hai.
          </p>
        </Card>

        <Card icon={Route} title="3. A* aur UCS (raasta kaise dhoondte hain)">
          <p>
            Dono algorithms map par sabse chhota raasta dhoondte hain. <b className="text-slate-200">UCS</b>{" "}
            har baar sabse sasta path kholta hai: <Code>f = g</Code>.
          </p>
          <p>
            <b className="text-slate-200">A*</b> ek andaza bhi jodta hai ke goal tak seedhi lakeer mein
            kitna bacha: <Code>f = g + h</Code>. Seedhi lakeer kabhi asli raaste se lambi nahi hoti, isliye
            A* ka jawab bhi sahi (optimal) rehta hai.
          </p>
          <p>
            Dono ka cost barabar aata hai, lekin A* aam taur par kam nodes dekhta hai. Yeh har haalat mein
            behtar nahi hota (Analytics aur comparison report mein dekh sakte ho).
          </p>
        </Card>

        <Card icon={BatteryCharging} title="4. Battery model">
          <p>
            Yeh ek <b className="text-slate-200">taaleemi andaza</b> hai, asli drone physics nahi:
          </p>
          <p>
            <Code>energy = distance_km x (2.0 + weight_kg x 0.4)</Code>
          </p>
          <p>
            Jaate waqt package ka wazan hota hai, wapsi par nahi. 20% battery hamesha reserve rehti
            hai. Har trip ke baad drone depot par 100% charge hota hai. Ek trip mein ek hi order jata
            hai.
          </p>
        </Card>

        <Card icon={TriangleAlert} title="5. Block edge aur uski hadd">
          <p>
            Kisi raaste par tala lagane se chalti aur shuru na hui missions naya raasta dhoondti hain (A*
            se). Agar raasta na mile ya battery kam pade, to mission fail hoti hai aur wajah likhi
            jati hai.
          </p>
          <p>
            <b className="text-amber-300">Limitation:</b> block ke baad CSP dobara nahi chalta, sirf
            raaste badalte hain. Isliye koi delivery late ho sakti hai. Behtar tareeqa future work hai.
          </p>
        </Card>

        <Card icon={ListChecks} title="6. Analytics ke numbers">
          <p>
            Yeh sab asli run se nikalte hain, kuch hard-coded nahi. <b className="text-slate-200">Planned</b>{" "}
            CSP ka hisaab hai, <b className="text-slate-200">Actual</b> simulator ne chalke naapa.
          </p>
          <p>
            Average delivery time ka matlab hai <Code>delivered_at - release_time</Code>. Energy battery
            percentage points ka jod hai.
          </p>
        </Card>
      </div>
    </div>
  );
}