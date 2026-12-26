// Attribution for the camera feeds the vision layers show; lands in the "Data attribution" list.
import { registerDynamicCredit } from '../../data/dataCredits.js';

const CREDIT = {
  key: 'argus-vision-cameras',
  html:
    'Camera frames: Powered by TfL Open Data; Contains OS data © Crown copyright and database rights 2016; ' +
    'Geomni UK Map data © and database rights 2019; Caltrans; City of Austin',
};

export const registerVisionCredits = (viewer) => registerDynamicCredit(viewer, CREDIT);
