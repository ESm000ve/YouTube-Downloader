// Material Design 3 Ripple Effect
document.addEventListener('click', function(e) {
    const target = e.target.closest('.m-btn, .m-icon-btn, .m-segmented-btn label');
    if (!target || target.disabled) return;

    const rect = target.getBoundingClientRect();
    const ripple = document.createElement('span');
    const diameter = Math.max(rect.width, rect.height);
    const radius = diameter / 2;

    ripple.style.width = ripple.style.height = `${diameter}px`;
    ripple.style.left = `${e.clientX - rect.left - radius}px`;
    ripple.style.top = `${e.clientY - rect.top - radius}px`;
    ripple.style.position = 'absolute';
    ripple.style.borderRadius = '50%';
    ripple.style.backgroundColor = 'currentColor';
    ripple.style.opacity = '0.3';
    ripple.style.transform = 'scale(0)';
    ripple.style.animation = 'm3-ripple-anim 0.6s linear';
    ripple.style.pointerEvents = 'none';

    // Apply necessary styles to target container
    const compStyle = window.getComputedStyle(target);
    if (compStyle.position === 'static') {
        target.style.position = 'relative';
    }
    target.style.overflow = 'hidden';

    target.appendChild(ripple);

    setTimeout(() => {
        ripple.remove();
    }, 600);
});

// Inject animation CSS
const style = document.createElement('style');
style.innerHTML = `
@keyframes m3-ripple-anim {
  to {
    transform: scale(4);
    opacity: 0;
  }
}
`;
document.head.appendChild(style);
