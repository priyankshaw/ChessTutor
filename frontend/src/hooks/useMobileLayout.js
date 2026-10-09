import { useSyncExternalStore } from 'react';

const query = '(max-width: 700px)';
const subscribe = callback => {
  const media = window.matchMedia(query);
  media.addEventListener('change', callback);
  return () => media.removeEventListener('change', callback);
};
const snapshot = () => window.matchMedia(query).matches;

export default function useMobileLayout() {
  return useSyncExternalStore(subscribe, snapshot, () => false);
}
