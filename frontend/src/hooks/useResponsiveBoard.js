import { useEffect, useState } from 'react';

// Keep the board and its evaluation bar on one shared, measured size.
export default function useResponsiveBoard(preferredSize, reservedWidth = 0, reservedHeight = null, fitContainerHeight = false) {
  const [container, setContainer] = useState(null);
  const [size, setSize] = useState(preferredSize);

  useEffect(() => {
    if (!container) return;
    const update = () => {
      if (!container.clientWidth) return; // Keep the last size while a saved workspace is hidden.
      const landscape = fitContainerHeight && window.innerWidth > window.innerHeight;
      const availableWidth = Math.max(1, (landscape ? (container.clientWidth - 12) / 2 : container.clientWidth) - reservedWidth);
      const occupied = fitContainerHeight ? [...container.querySelectorAll(landscape ? '.board-player-row, .interactive-analysis-error' : '.mobile-coach, .board-player-row, .interactive-analysis-error')]
        .reduce((height, slot) => height + slot.getBoundingClientRect().height, reservedHeight || 0) : 0;
      const availableHeight = fitContainerHeight ? Math.max(64, container.clientHeight - occupied)
        : reservedHeight != null ? Math.max(180, window.innerHeight - reservedHeight)
        : window.innerWidth >= 1024 ? Math.max(260, window.innerHeight - 230) : Infinity;
      setSize(Math.floor(Math.min(preferredSize, availableWidth, availableHeight)));
    };
    const observer = new ResizeObserver(update);
    observer.observe(container);
    window.addEventListener('resize', update);
    update();
    return () => {
      observer.disconnect();
      window.removeEventListener('resize', update);
    };
  }, [container, preferredSize, reservedWidth, reservedHeight, fitContainerHeight]);

  return { containerRef: setContainer, size };
}
