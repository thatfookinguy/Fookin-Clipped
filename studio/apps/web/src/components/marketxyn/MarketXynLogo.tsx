import { useState } from "react";
import { MX_BRAND } from "./brand";

type Props = {
  withWordmark?: boolean;
  className?: string;
  onClick?: () => void;
  /** compact = mark only in tight bars */
  size?: "sm" | "md";
};

export function MarketXynLogo({
  withWordmark = true,
  className = "",
  onClick,
  size = "md",
}: Props) {
  const [imgOk, setImgOk] = useState(true);
  const Tag = onClick ? "button" : "div";
  const dim = size === "sm" ? 28 : 36;

  return (
    <Tag
      type={onClick ? "button" : undefined}
      className={`mx-brand ${className}`.trim()}
      onClick={onClick}
      aria-label={MX_BRAND.name}
    >
      {imgOk ? (
        <img
          src={MX_BRAND.logoSrc}
          alt=""
          width={dim}
          height={dim}
          className="mx-logo-mark"
          style={{ width: dim, height: dim, objectFit: "contain", background: "transparent", boxShadow: "none" }}
          onError={() => setImgOk(false)}
        />
      ) : (
        <span className="mx-logo-mark" aria-hidden>
          {MX_BRAND.mark}
        </span>
      )}
      {withWordmark && (
        <span className="mx-brand-text">
          <span className="mx-brand-name">{MX_BRAND.name}</span>
          <span className="mx-brand-tag">{MX_BRAND.tagline}</span>
        </span>
      )}
    </Tag>
  );
}
