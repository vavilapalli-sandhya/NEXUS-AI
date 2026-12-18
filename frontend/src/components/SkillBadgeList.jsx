export default function SkillBadgeList({
  skills = [],
  variant = "primary",
  limit = null,
  emptyLabel = "No skills detected",
}) {
  if (!skills || skills.length === 0) {
    return <span className="skill-pill muted">{emptyLabel}</span>;
  }

  const visibleSkills = limit ? skills.slice(0, limit) : skills;
  const remainingCount = limit && skills.length > limit ? skills.length - limit : 0;

  const variantClassMap = {
    primary: "skill-pill",
    recommended: "skill-pill recommended",
    matched: "skill-pill matched",
    missing: "skill-pill missing",
    muted: "skill-pill muted",
  };
  const pillClass = variantClassMap[variant] || "skill-pill";

  return (
    <div className="skills-wrap">
      {visibleSkills.map((skill) => (
        <span key={skill} className={pillClass}>
          {skill}
        </span>
      ))}
      {remainingCount > 0 && (
        <span className="skill-pill muted">+{remainingCount} more</span>
      )}
    </div>
  );
}
