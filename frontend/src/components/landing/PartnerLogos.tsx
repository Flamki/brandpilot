import { motion } from "framer-motion";

const sources = [
  "Instagram",
  "Google Reviews",
  "X / Twitter",
  "Facebook",
  "Reddit",
  "YouTube",
  "Competitor Sites",
  "Industry News",
];

export function PartnerLogos() {
  return (
    <section className="lxp-partners" aria-label="Data sources">
      <motion.div
        className="lxp-partners-track"
        animate={{ x: ["0%", "-50%"] }}
        transition={{ duration: 28, repeat: Infinity, ease: "linear" }}
      >
        {[...sources, ...sources].map((name, index) => (
          <span key={`${name}-${index}`}>{name}</span>
        ))}
      </motion.div>
    </section>
  );
}
