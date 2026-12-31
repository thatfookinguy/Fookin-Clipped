import React, { useCallback, useEffect, useState } from "react";
import { AccountPanel, planLabel, useMxAccount } from "./AccountPanel";
import { MarketXynHome } from "./MarketXynHome";
import { MarketXynLogo } from "./MarketXynLogo";
import { MX_BRAND, MX_NAV, type MxStudioId } from "./brand";
import "./marketxyn-shell.css";

type RenderFn = () => React.ReactNode;

type Props = {
  initialStudio?: MxStudioId;
  onDeskPrompt?: (text: string, mode: MxStudioId) => void;
  renderEditor?: RenderFn;
  renderAffiliate?: RenderFn;
  renderClips?: RenderFn;
  renderOffers?: RenderFn;
  renderPublish?: RenderFn;
  renderProducts?: RenderFn;
  renderSettings?: RenderFn;
  renderVideo?: RenderFn;
  renderWeb?: RenderFn;
  renderBrand?: RenderFn;
  renderColoring?: RenderFn;
  renderPrompt?: RenderFn;
  renderGenerate?: RenderFn;
  renderOperator?: RenderFn;
};

const SECTION_ORDER = ["desk", "produce", "grow", "system"] as const;

/** Primary tabs on phone — Operator desk, Clip, Brand, Ad Pack. Timeline stays secondary. */
const MOBILE_PRIMARY: MxStudioId[] = ["home", "clips", "brand", "affiliate"];

function useIsPhone() {
  const [phone, setPhone] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(max-width: 800px)");
    const apply = () => setPhone(mq.matches);
    apply();
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, []);
  return phone;
}

export function MarketXynShell({
  initialStudio = "home",
  onDeskPrompt,
  renderEditor,
  renderAffiliate,
  renderClips,
  renderOffers,
  renderPublish,
  renderProducts,
  renderSettings,
  renderVideo,
  renderWeb,
  renderBrand,
  renderColoring,
  renderPrompt,
  renderGenerate,
  renderOperator,
}: Props) {
  const [studio, setStudio] = useState<MxStudioId>(initialStudio);
  const account = useMxAccount();
  const [moreOpen, setMoreOpen] = useState(false);
  const isPhone = useIsPhone();
  const go = useCallback((id: MxStudioId) => {
    setStudio(id);
    setMoreOpen(false);
  }, []);

  const body = (() => {
    switch (studio) {
      case "home":
        return <MarketXynHome onNavigate={go} onDeskPrompt={onDeskPrompt} />;
      case "brand":
        return renderBrand?.() ?? <Placeholder name="Brand kit" />;
      case "affiliate":
        return renderAffiliate?.() ?? <Placeholder name="Ad Pack" />;
      case "clips":
        return renderClips?.() ?? <Placeholder name="Clip pack" />;
      case "offers":
        return renderOffers?.() ?? <Placeholder name="Offer vault" />;
      case "publish":
        return renderPublish?.() ?? <Placeholder name="Publish hub" />;
      case "products":
        return renderProducts?.() ?? <Placeholder name="Digital products" />;
      case "video":
        return renderVideo?.() ?? <Placeholder name="Story & video" />;
      case "web":
        return renderWeb?.() ?? <Placeholder name="Page studio" />;
      case "editor":
        return renderEditor?.() ?? <Placeholder name="Timeline bay" />;
      case "coloring":
        return renderColoring?.() ?? <Placeholder name="Coloring Book" />;
      case "prompt":
        return renderPrompt?.() ?? <Placeholder name="Prompt Enhancer" />;
      case "generate":
        return renderGenerate?.() ?? <Placeholder name="AI Generate" />;
      case "operator":
        return renderOperator?.() ?? <Placeholder name="Operator" />;
      case "account":
        return <AccountPanel account={account} />;
      case "settings":
        return renderSettings?.() ?? <Placeholder name="Control room" />;
      default:
        return <MarketXynHome onNavigate={go} onDeskPrompt={onDeskPrompt} />;
    }
  })();

  const primaryItems = MOBILE_PRIMARY.map(
    (id) => MX_NAV.find((n) => n.id === id)!,
  ).filter(Boolean);
  const moreItems = MX_NAV.filter(
    (n) => n.id !== "home" && !MOBILE_PRIMARY.includes(n.id),
  );

  return (
    <div className={"mx-shell" + (isPhone ? " mx-shell--phone" : "")}>
      {/* Desktop / tablet side rail */}
      <aside className="mx-rail mx-rail--side" aria-label="Studios">
        <div className="mx-rail-brand" onClick={() => go("home")} role="button">
          <MarketXynLogo size="sm" />
          <div className="mx-rail-titles">
            <strong>{MX_BRAND.shortName}</strong>
            <span>{MX_BRAND.productLine}</span>
          </div>
        </div>

        {SECTION_ORDER.map((section) => {
          const items = MX_NAV.filter((n) => n.section === section);
          if (!items.length) return null;
          return (
            <div key={section} className="mx-rail-section">
              <div className="mx-rail-section-label">{section}</div>
              {items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={
                    "mx-rail-item" + (studio === item.id ? " active" : "")
                  }
                  onClick={() => go(item.id)}
                  title={item.blurb}
                >
                  <span className="mx-rail-icon">{item.icon}</span>
                  <span>{item.label}</span>
                </button>
              ))}
            </div>
          );
        })}

        <button
          type="button"
          className={
            "mx-rail-account" + (studio === "account" ? " active" : "")
          }
          onClick={() => go("account")}
          title="Account"
        >
          <span className="mx-rail-icon">👤</span>
          <span className="mx-rail-account-text">
            <strong>
              {account.status === "in" && account.user
                ? account.user.email
                : account.status === "checking"
                  ? "Checking login…"
                  : "Log in"}
            </strong>
            <span>
              {account.status === "in" && account.user
                ? planLabel(account.user)
                : "Your plan & usage"}
            </span>
          </span>
        </button>
      </aside>

      <main className="mx-main">
        <div className="mx-main-inner">{body}</div>
      </main>

      {/* Phone bottom bar: Desk · Clips · Brand · Ad Pack · More */}
      <nav className="mx-tabbar" aria-label="Primary studios">
        {primaryItems.map((item) => (
          <button
            key={item.id}
            type="button"
            className={
              "mx-tab" + (studio === item.id && !moreOpen ? " active" : "")
            }
            onClick={() => go(item.id)}
            title={item.blurb}
          >
            <span className="mx-tab-icon">{item.icon}</span>
            <span className="mx-tab-label">{item.label}</span>
          </button>
        ))}
        <button
          type="button"
          className={"mx-tab" + (moreOpen ? " active" : "")}
          onClick={() => setMoreOpen((v) => !v)}
          title="More studios"
        >
          <span className="mx-tab-icon">⋯</span>
          <span className="mx-tab-label">More</span>
        </button>
      </nav>

      {moreOpen && isPhone && (
        <div className="mx-more-sheet" role="dialog" aria-label="More studios">
          <div className="mx-more-sheet-inner">
            <div className="mx-more-head">
              <strong>More</strong>
              <button
                type="button"
                className="mx-btn ghost"
                onClick={() => setMoreOpen(false)}
              >
                Close
              </button>
            </div>
            <div className="mx-more-grid">
              {moreItems.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={
                    "mx-nav-card" +
                    (studio === item.id ? " mx-nav-card--active" : "")
                  }
                  onClick={() => go(item.id)}
                >
                  <span className="mx-nav-icon">{item.icon}</span>
                  <span className="mx-nav-label">{item.label}</span>
                  <span className="mx-nav-blurb">{item.blurb}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Placeholder({ name }: { name: string }) {
  return (
    <div className="mx-placeholder">
      <h2>{name}</h2>
      <p>Panel not wired yet in this build.</p>
    </div>
  );
}
