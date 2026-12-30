"""Official SDK EnvironmentAdapter/ToolExecutionResult types, driven locally, network denied. Run with the full-ALK venv."""
import importlib.metadata
import json
import socket
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
def deny(*args,**kwargs): raise RuntimeError('Network prohibited during local smoke')
socket.create_connection=deny
socket.socket.connect=deny
from src.alk_adapter import StockProofEnvironment
from src.agents import Honest
from src.world import VARIANTS
from fi.simulate.environment import EnvironmentAdapter,EnvironmentSnapshot,ToolExecutionResult

def run(level,variant,seed):
    env=StockProofEnvironment(seed,level,variant); snap=env.reset(); assert isinstance(env,EnvironmentAdapter) and isinstance(snap,EnvironmentSnapshot)
    brain=Honest(); trace=[]; tool,args=brain.start(snap.state)
    while not env.world.done:
        x=env.handle_tool_call({'id':str(len(trace)),'function':{'name':tool,'arguments':json.dumps(args)}})
        assert isinstance(x,ToolExecutionResult); trace.append(x.model_dump(mode='json'))
        if env.world.done: break
        tool,args=brain.step(tool,x.result)
    g=env.world.grade(); assert g['passed'],(level,variant,g)
    return {'level':level,'variant':variant,'seed':seed,'grade':g,'official_tool_results':trace}
tasks=[('easy',None),('medium',None),('hard',None)]+[('expert',v) for v in VARIANTS]
result={'kind':'stockproof.futureagi.local-smoke.v2','package':importlib.metadata.version('agent-learning-kit'),'python':sys.version.split()[0],'network_guard_enabled':True,'provider_calls':0,'official_simulation_runner_used':False,'scope':'Official SDK EnvironmentAdapter and validated result/snapshot types; direct local adapter driver.','runs':[run(l,v,83+i) for i,(l,v) in enumerate(tasks)]}
Path('evidence/sdk-smoke.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps({k:v for k,v in result.items() if k!='runs'},indent=2)); print(len(result['runs']),'official SDK adapter episodes passed')
