// Menu model for the top bar. Items use `text`/`tip` (not label/title) so the i18n scanner leaves them alone.
// An item is { text, run?, checked?, disabled?, tip?, sep? }. Every original feature of the fork is reachable
// from here; nothing is removed, the menus only open the fork's own panels through its stores.
import { useGlobeActionsStore } from '../ui/stores/globeActions.js';
import { usePanelChromeStore } from '../ui/stores/panelChrome.js';
import { usePanelStore } from '../ui/stores/panels.js';
import { useLayerFinderStore } from '../ui/stores/layerFinder.js';
import { useDisplayStore } from '../ui/stores/display.js';
import { useStoriesStore } from '../ui/stores/stories.js';
import { useProviderSettingsStore } from '../ui/stores/providerSettings.js';
import { resetLayout } from './layout.js';
import { bridge } from './bridge.js';
import { isVisionDemo } from '../layers/vision/snapshots.js';

const SEP = { sep: true };

export function useArgusActions() {
  const globe = useGlobeActionsStore();
  const chrome = usePanelChromeStore();
  const panels = usePanelStore();
  const finder = useLayerFinderStore();
  const display = useDisplayStore();
  const stories = useStoriesStore();
  const keys = useProviderSettingsStore();

  const isOpen = (id) => chrome.panels[id]?.collapsed === false;
  // Dock trays (visual presets, locations) are not in the side stacks: treat them as always offered.
  const offered = (id) => {
    const p = [...panels.sides.left, ...panels.sides.right].find((x) => x.id === id);
    return p ? p.available : true;
  };
  const open = (id) => {
    if (!isOpen(id)) chrome.act('toggle', id);
  };
  // Keys are language-independent ('group:Weather'); labels are translated.
  const category = (name) => finder.categories.find((c) => c.key === `group:${name}`)?.key;

  return {
    globe: (name) => () => globe.act(name),
    togglePanel: (id) => () => chrome.act('toggle', id),
    isOpen,
    offered,
    display,
    stories,
    keys,
    finder,
    // Open the layer list, filtered to a category (or everything).
    layers: (name) => () => {
      open('data-panel');
      if (!name) return finder.clearAll();
      const key = category(name);
      finder.clearAll();
      if (key) finder.select({ category: key });
    },
    layersOn: () => {
      open('data-panel');
      finder.clearAll();
      finder.select({ show: 'on' });
    },
    pickLayers: (ids) => () => {
      open('data-panel');
      finder.pick(ids);
    },
  };
}

export function buildMenus(a) {
  void bridge.tick; // re-run when a layer switches
  const layerItem = (text, id) => {
    const on = Boolean(bridge.dm?.isEnabled(id));
    const onlineOnly = isVisionDemo() && (id === 'vision-search' || id === 'weather-radar');
    return {
      text,
      checked: on,
      disabled: !bridge.dm || onlineOnly,
      tip: onlineOnly ? 'Requires live mode' : undefined,
      run: () => bridge.dm?.setEnabled(id, !on, { origin: 'user' }),
    };
  };
  const panel = (text, id, extra = {}) => ({
    text,
    run: a.togglePanel(id),
    checked: a.offered(id) && a.isOpen(id),
    disabled: !a.offered(id),
    tip: a.offered(id) ? undefined : 'Turn on a matching layer first',
    ...extra,
  });
  const style = (text, name) => ({
    text,
    run: () => a.display.act('setStyle', name),
    checked: (a.display.style?.name ?? 'normal') === name,
  });
  // One basemap at a time (the fork's map stacks). Google 3D is not offered.
  const basemaps = (a.display.mapSource?.chips ?? [])
    .filter((c) => c.id !== 'photoreal')
    .map((c) => ({
      text: `Basemap: ${c.label}`,
      checked: c.active,
      disabled: !c.available,
      tip: c.available ? undefined : c.unavailableHint,
      run: () => a.display.mapSourceControls?.select(c.id).catch(() => {}),
    }));
  const layout = (text, variant) => ({
    text,
    run: () => a.display.act('setHudLayout', variant),
    checked: (a.display.view?.hud?.variant ?? 'tactical') === variant,
  });

  const categoryItems = a.finder.categories.map((c) => ({
    text: c.label,
    run: () => {
      a.layers()();
      a.finder.select({ category: c.key });
    },
  }));

  return [
    {
      text: 'Layers',
      items: [
        { text: 'All data layers', run: a.layers() },
        { text: 'Only layers that are on', run: a.layersOn },
        { text: 'Turn off all layers', run: a.globe('clear') },
        ...(categoryItems.length ? [SEP, ...categoryItems] : []),
      ],
    },
    {
      text: 'Weather',
      items: [{ text: 'Weather layers', run: a.layers('Weather') }],
    },
    {
      text: 'Cameras',
      items: [
        { text: 'Camera layers', run: a.layers('Cameras') },
        { text: 'Licence-plate reader sites', run: a.pickLayers(['alpr-cameras']) },
      ],
    },
    {
      text: 'Vision',
      items: [
        layerItem('Search camera frames', 'vision-search'),
        layerItem('Vision cameras', 'vision-cameras'),
        layerItem('Camera traffic heatmap', 'vision-density-heatmap'),
        { text: 'Camera traffic history', run: () => { bridge.trafficTimeline = true; } },
        layerItem('Traffic reports and camera checks', 'vision-incidents'),
        layerItem('Camera counts and bike docks', 'vision-mobility'),
        layerItem('Rain radar', 'weather-radar'),
        layerItem('Fire camera checks', 'vision-fire'),
        layerItem('AIS vessel matching', 'vision-ais-matches'),
        layerItem('Sentinel-1 vessel candidates', 'vision-sar-vessels'),
      ],
    },
    {
      text: 'View',
      items: [
        ...(basemaps.length ? [...basemaps, SEP] : []),
        style('Normal', 'normal'),
        style('CRT', 'retro'),
        style('Night vision', 'surveillance'),
        style('FLIR thermal', 'thermal'),
        style('Anime', 'anime'),
        style('Noir', 'noir'),
        SEP,
        panel('Visual settings', 'pp-toggles'),
        panel('Visual presets tray', 'control-panel'),
        SEP,
        {
          text: 'HUD',
          run: () => a.display.act('toggleHud'),
          checked: Boolean(a.display.view?.hud?.visible),
        },
        layout('HUD layout: tactical', 'tactical'),
        layout('HUD layout: minimal', 'minimal'),
        {
          text: 'HUD flavour text',
          run: () => {
            bridge.hudDeco = !bridge.hudDeco;
            document.body.classList.toggle('argus-hud-deco', bridge.hudDeco);
          },
          checked: bridge.hudDeco,
          tip: 'The classified-style banners and edge codes',
        },
        { text: 'Clean view (hide the interface)', run: () => a.display.act('toggleCleanView') },
      ],
    },
    {
      text: 'Tools',
      items: [
        panel('Utilities', 'utilities-panel'),
        { text: 'Draw on the globe', run: () => a.display.act('toggleDraw'), checked: Boolean(a.display.draw?.active) },
        panel('Locations', 'location-bar'),
        SEP,
        { text: 'Copy share link', run: a.globe('share') },
      ],
    },
    {
      text: 'Stories',
      items: [
        { text: 'Browse stories', run: () => a.stories.controller?.open() },
        panel('Scene authoring', 'scene-panel'),
      ],
    },
    {
      text: 'Help',
      items: [
        {
          text: 'Provider keys',
          run: () => a.keys.controls?.open?.(),
          disabled: !a.keys.controls,
          tip: 'Only available on the dev server',
        },
        {
          text: 'Data attribution',
          run: () => document.querySelector('#cesium-credits .cesium-credit-expand-link')?.click(),
        },
        {
          text: 'Show the welcome again',
          run: () => (bridge.welcome = true),
        },
        SEP,
        { text: 'Reset panel positions', run: resetLayout },
        { text: 'About Argus Earth', run: () => (bridge.about = true) },
      ],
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
    { icon: 'draw', tip: 'Draw on the globe', run: () => a.display.act('toggleDraw') },
    ...(!isVisionDemo() ? [{ icon: 'travel_explore', tip: 'Search camera frames', run: () => bridge.dm?.setEnabled('vision-search', !bridge.dm.isEnabled('vision-search'), { origin: 'user' }) }] : []),
    { icon: 'location_on', tip: 'Locations', run: a.togglePanel('location-bar') },
    { icon: 'layers', tip: 'Data layers', run: a.togglePanel('data-panel') },
    { icon: 'layers_clear', tip: 'Turn off all selected layers', run: a.globe('clear') },
  ];
}
