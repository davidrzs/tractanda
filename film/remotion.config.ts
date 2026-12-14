import {Config} from '@remotion/cli/config';

Config.setConcurrency(2); // two browser tabs: about 1 GB of memory
Config.setVideoImageFormat('jpeg');
Config.setJpegQuality(95);
Config.setPixelFormat('yuv420p');
Config.setColorSpace('bt709'); // written into the file, so every player shows the same red
