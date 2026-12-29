export function isVisionDemo(search = globalThis.location?.search) {
  return new URLSearchParams(search).get('demo') === '1';
}

export function visionSnapshot(name) {
  const directory = isVisionDemo() ? 'vision-demo' : 'vision';
  return `/${directory}/${name}.json`;
}
