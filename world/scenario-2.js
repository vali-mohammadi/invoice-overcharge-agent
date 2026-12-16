// Entry for scenario 2. The story module is written by scripts/world/log_to_story.py from a real run log.
import story from './story-2.js';
import { makeWorld } from './scene.js';

export default makeWorld(story, { name: 'case01-plain-tool', title: 'One plain tool and a gate that asks what is missing' });
