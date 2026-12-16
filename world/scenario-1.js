// Entry for scenario 1. The story module is written by scripts/world/log_to_story.py from a real run log.
import story from './story-1.js';
import { makeWorld } from './scene.js';

export default makeWorld(story, { name: 'case01-careful-agent', title: 'The careful agent pays nothing' });
