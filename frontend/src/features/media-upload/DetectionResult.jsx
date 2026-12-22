function formatConfidence(value) {
  if (!Number.isFinite(value)) {
    return "Unavailable";
  }

  const percent = value <= 1 ? value * 100 : value;
  return `${Math.round(percent)}%`;
}

function DetectionResult({ result }) {
  if (!result) {
    return null;
  }

  return (
    <section className="detection-result" aria-live="polite">
      <h2 className="detection-result__title">Detection result</h2>
      <dl className="detection-result__grid">
        <div>
          <dt>Prediction</dt>
          <dd>{result.prediction}</dd>
        </div>
        <div>
          <dt>Confidence</dt>
          <dd>{formatConfidence(result.confidence)}</dd>
        </div>
        <div>
          <dt>Modality</dt>
          <dd>{result.modality}</dd>
        </div>
      </dl>
      <p className="detection-result__note">
        This EfficientNet-B0 model was trained on CIFAKE images. Its prediction
        can be wrong, especially for images unlike its training data.
      </p>
    </section>
  );
}

export default DetectionResult;
