
/**
 * Shown while the OpenReel editor chunk loads inside Timeline bay.
 */
export function TimelineBaySkeleton() {
  return (
    <div className="mx-skel" role="status" aria-label="Loading timeline editor">
      <div className="mx-skel-top">
        <div className="mx-skel-block mx-skel-shimmer" style={{ width: 120, height: 28 }} />
        <div className="mx-skel-spacer" />
        <div className="mx-skel-block mx-skel-shimmer" style={{ width: 72, height: 28 }} />
        <div className="mx-skel-block mx-skel-shimmer" style={{ width: 72, height: 28 }} />
      </div>

      <div className="mx-skel-body">
        <div className="mx-skel-side">
          <div className="mx-skel-block mx-skel-shimmer" style={{ height: 14, width: "60%", marginBottom: 12 }} />
          {[0, 1, 2, 3, 4].map((i) => (
            <div key={i} className="mx-skel-thumb mx-skel-shimmer" />
          ))}
        </div>

        <div className="mx-skel-center">
          <div className="mx-skel-preview mx-skel-shimmer" />
          <p className="mx-skel-caption">Loading timeline engine…</p>
        </div>

        <div className="mx-skel-side mx-skel-side-right">
          <div className="mx-skel-block mx-skel-shimmer" style={{ height: 14, width: "50%", marginBottom: 12 }} />
          <div className="mx-skel-block mx-skel-shimmer" style={{ height: 80, marginBottom: 10 }} />
          <div className="mx-skel-block mx-skel-shimmer" style={{ height: 80, marginBottom: 10 }} />
          <div className="mx-skel-block mx-skel-shimmer" style={{ height: 120 }} />
        </div>
      </div>

      <div className="mx-skel-timeline">
        <div className="mx-skel-block mx-skel-shimmer" style={{ height: 12, width: "30%", marginBottom: 10 }} />
        <div className="mx-skel-tracks">
          <div className="mx-skel-track mx-skel-shimmer" />
          <div className="mx-skel-track mx-skel-shimmer" style={{ width: "70%" }} />
          <div className="mx-skel-track mx-skel-shimmer" style={{ width: "45%" }} />
        </div>
      </div>
    </div>
  );
}
