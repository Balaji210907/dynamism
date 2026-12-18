import { CheckSealIcon } from "../icons";

const CAPABILITIES = ["Local AI", "Verified Output", "Complete Control"];

export function HeroBanner() {
  return (
    <section className="hero-shell relative isolate flex min-h-[176px] items-center overflow-hidden rounded-[20px] px-6 py-6 sm:px-8 lg:h-[186px] lg:px-10 lg:py-0">
      <div aria-hidden className="hero-waves pointer-events-none absolute inset-0 overflow-hidden" />
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src="/assets/neural-brain.jpg"
        alt=""
        aria-hidden
        className="hero-art pointer-events-none absolute -right-4 top-1/2 hidden h-[230px] w-[52%] -translate-y-1/2 object-cover object-right sm:block lg:h-[270px]"
      />
      <div className="relative z-10 max-w-[620px]">
        <h1 className="text-[29px] font-bold leading-[1.15] tracking-[-0.025em] text-white sm:text-[34px]">
          Welcome to DYNAMISM
        </h1>
        <p className="mt-2 text-[15px] leading-relaxed text-white/80 sm:text-[17.5px]">
          Transform information into trusted, professional deliverables
        </p>
        <div className="mt-5 flex flex-wrap gap-2.5">
          {CAPABILITIES.map((label) => (
            <span
              key={label}
              className="flex h-[33px] items-center gap-2 rounded-full border border-white/10 bg-white/10 px-3.5 text-[12px] font-semibold text-white/95 backdrop-blur-sm"
            >
              <CheckSealIcon size={16} className="text-[#22c55e]" />
              {label}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
