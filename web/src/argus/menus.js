// Menu model for the top bar. Items use `text`/`tip` (not label/title) so the i18n scanner leaves them alone.
// An item is { text, run?, checked?, disabled?, tip?, sep? }.
import { useGlobeActionsStore } from '../ui/stores/globeActions.js';
import { usePanelChromeStore } from '../ui/stores/panelChrome.js';

export function useArgusActions() {
  const globe = useGlobeActionsStore();
  const chrome = usePanelChromeStore();
  return {
    globe: (name) => () => globe.act(name),
    // Open a fork panel, or close it if it is already open.
    panel: (id) => () => chrome.act('toggle', id),
  };
}

export function buildMenus(a) {
  return [
    {
      text: 'Tools',
      items: [{ text: 'Copy share link', run: a.globe('share') }],
    },
  ];
}

export function buildToolbar(a) {
  return [
    { icon: 'public', tip: 'Reset to the full globe', run: a.globe('reset') },
    { icon: 'my_location', tip: 'Back to live at the start view', run: a.globe('home') },
    { icon: 'view_in_ar', tip: 'Tilt or straighten the map', run: a.globe('tilt') },
    { icon: 'navigation', tip: 'North up', run: a.globe('northUp') },
    { sep: true },
    { icon: 'location_on', tip: 'Locations', run: a.panel('location-bar') },
    { icon: 'layers', tip: 'Data layers', run: a.panel('data-panel') },
    { icon: 'layers_clear', tip: 'Turn off all selected layers', run: a.globe('clear') },
  ];
}
