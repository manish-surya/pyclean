/* ================================================================
   PyClean Website — main.js
   Scroll effects, animations, terminal typer, mobile menu
   ================================================================ */

'use strict';

// ─── NAV SCROLL ──────────────────────────────────────────────
const nav = document.getElementById('nav');
function updateNav() {
  nav.classList.toggle('scrolled', window.scrollY > 20);
}
window.addEventListener('scroll', updateNav, { passive: true });
updateNav();

// ─── MOBILE MENU ─────────────────────────────────────────────
const mobileBtn = document.getElementById('mobile-menu-btn');
const navLinks  = document.querySelector('.nav-links');
mobileBtn.addEventListener('click', () => {
  navLinks.classList.toggle('open');
  const open = navLinks.classList.contains('open');
  mobileBtn.setAttribute('aria-expanded', String(open));
});
document.addEventListener('click', (e) => {
  if (!nav.contains(e.target)) navLinks.classList.remove('open');
});

// ─── REVEAL ON SCROLL ────────────────────────────────────────
const observer = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add('visible');
        // Stagger children inside reveal containers
        entry.target.querySelectorAll('.card, .feature, .community-card, .roadmap-item, .install-card').forEach((child, i) => {
          child.style.transitionDelay = `${i * 0.07}s`;
        });
      }
    });
  },
  { threshold: 0.08, rootMargin: '0px 0px -40px 0px' }
);

document.querySelectorAll('.reveal').forEach((el) => observer.observe(el));

// ─── TERMINAL TYPER ──────────────────────────────────────────
const lines = [
  { cmd: 'pip install pyclean', outputs: ['Successfully installed pyclean-0.3.0 ✓'] },
  { cmd: 'pyclean doctor',      outputs: ['✅  Python 3.12.4', '✅  Ruff 0.6.1', '✅  All tools ready'] },
  { cmd: 'pyclean clean .',     outputs: ['Formatted 12 files  ·  Fixed 8 issues  ·  142ms ⚡'] },
  { cmd: 'pyclean health',      outputs: ['Overall Score: 82/100 ████████░░  Good 🟢'] },
];

const cmdEl    = document.getElementById('typed-cmd');
const cursorEl = document.getElementById('cursor');
const outputEl = document.getElementById('terminal-output');

let lineIdx = 0;

function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

async function typeCmd(text) {
  cmdEl.textContent = '';
  for (const ch of text) {
    cmdEl.textContent += ch;
    await sleep(42 + Math.random() * 30);
  }
}

async function showOutputLines(lines) {
  outputEl.innerHTML = '';
  for (const line of lines) {
    await sleep(180);
    const div = document.createElement('div');
    div.style.cssText = 'color:#8b949e;font-size:0.8rem;padding:1px 0;opacity:0;transition:opacity 0.3s';
    div.textContent = line;
    outputEl.appendChild(div);
    requestAnimationFrame(() => requestAnimationFrame(() => { div.style.opacity = '1'; }));
  }
}

async function terminalLoop() {
  await sleep(800);
  while (true) {
    const { cmd, outputs } = lines[lineIdx % lines.length];
    cursorEl.style.display = 'inline';
    await typeCmd(cmd);
    cursorEl.style.display = 'none';
    await sleep(300);
    await showOutputLines(outputs);
    await sleep(2800);
    outputEl.innerHTML = '';
    cmdEl.textContent = '';
    cursorEl.style.display = 'inline';
    await sleep(500);
    lineIdx++;
  }
}

// Only run typer if elements are present (hero section visible)
if (cmdEl && cursorEl && outputEl) {
  terminalLoop().catch(() => {}); // silent fail if DOM removed
}

// ─── SMOOTH ANCHOR SCROLL ────────────────────────────────────
document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
  anchor.addEventListener('click', (e) => {
    const target = document.querySelector(anchor.getAttribute('href'));
    if (!target) return;
    e.preventDefault();
    navLinks.classList.remove('open');
    const offset = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--nav-height')) || 60;
    const top = target.getBoundingClientRect().top + window.scrollY - offset - 8;
    window.scrollTo({ top, behavior: 'smooth' });
  });
});
