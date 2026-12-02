"""Isolated observable global-task state probe. Does not change target choices."""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]
project=root/'native-global-task-shadow'
assert not project.exists()
src=project/'bots/submission/src';src.parent.mkdir(parents=True)
shutil.copytree(root/'native-upper-greedy/bots/submission/src',src)
for name in ('sdk','cmake'):
    (project/name).symlink_to(root/'mac-project'/name,target_is_directory=True)
shutil.copyfile(root/'mac-project/cambc.toml',project/'cambc.toml')
for name in ('jd_global_probe.h','jd_global_features.inc'):
    shutil.copyfile(Path(__file__).parent/name,src/name)
path=src/'bot.cpp';s=path.read_text()
s=s.replace('#include "bot.h"','#include "bot.h"\n#include "jd_global_probe.h"',1)
needle='    // The planner chose a bank trip first (APEX_PLAN).'
assert s.count(needle)==1
s=s.replace(needle,'#include "jd_global_features.inc"\n'+needle,1)
path.write_text(s)
print(project)
