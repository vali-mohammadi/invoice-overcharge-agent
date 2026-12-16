// Entry for scenario 3, the phone call. The story module is written by scripts/world/call_to_story.py from the recorded
// call (voice/sample) and its investigation run log; the page plays call-short.mp3 and follows its clock.
import story from './story-3.js';
import { makeWorld } from './scene.js';

export default makeWorld(story, { name: 'case01-phone-call', title: 'The phone call' });
