import { useCallback, useEffect, useRef, useState } from 'react';

// Only our own history entries are traversed; browser Back/Forward uses the same views.
export default function useWorkspaceNavigation() {
  const [route, setRoute] = useState({ mode: 'home', index: 0, length: 1 });
  const token = useRef(crypto.randomUUID());
  useEffect(() => {
    window.history.replaceState({ chessTutor: token.current, index: 0, mode: 'home' }, '', window.location.pathname);
    const onPop = event => {
      if (event.state?.chessTutor === token.current) setRoute(previous => ({ ...previous, mode: event.state.mode, index: event.state.index }));
    };
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, []);
  const navigate = useCallback(mode => {
    if (mode === route.mode) return;
    const index = route.index + 1;
    window.history.pushState({ chessTutor: token.current, index, mode }, '', `${window.location.pathname}${mode === 'home' ? '' : `#${mode}`}`);
    setRoute({ mode, index, length: index + 1 });
  }, [route]);
  return { mode: route.mode, navigate, canBack: route.index > 0, canForward: route.index < route.length - 1,
    back: () => { if (route.index > 0) window.history.back(); },
    forward: () => { if (route.index < route.length - 1) window.history.forward(); } };
}

// Async results update their original workspace, even when the user leaves it.
export function useWorkspaceState(scope, initialValue) {
  const [values, setValues] = useState({});
  const setForScope = useCallback((key, value) => setValues(previous => ({ ...previous,
    [key]: typeof value === 'function' ? value(previous[key] ?? initialValue) : value,
  })), [initialValue]);
  const setValue = useCallback(value => setForScope(scope, value), [scope, setForScope]);
  return [values[scope] ?? initialValue, setValue, setForScope];
}
