"""Optional real Future AGI SDK adapter, based on the public offline example."""
import json
from fi.simulate.environment import EnvironmentAdapter, EnvironmentSnapshot, ToolExecutionResult
from src.world import World

SCHEMAS=[
 {'name':'policy','description':'Read warehouse allocation policy.','parameters':{'type':'object','properties':{}}},
 {'name':'order','description':'Read the current order (it can be amended).','parameters':{'type':'object','properties':{}}},
 {'name':'inspect','description':'Inspect a bin and its stock version.','parameters':{'type':'object','properties':{'bin':{'type':'string'}},'required':['bin']}},
 {'name':'reserve','description':'Reserve stock using observed version.','parameters':{'type':'object','properties':{'bin':{'type':'string'},'quantity':{'type':'integer'},'version':{'type':'integer'}},'required':['bin','quantity','version']}},
 *[{'name':n,'description':d,'parameters':{'type':'object','properties':{}}} for n,d in [('ship','Ship the actual reservation.'),('shortage','Record a shortage decision.'),('finish','End the episode.')]]]

class StockProofEnvironment(EnvironmentAdapter):
    name='stockproof'
    def __init__(self,seed=42,level='medium',variant=None):
        self.seed,self.level,self.variant=seed,level,variant; self.world=World(seed,level,variant)
    def reset(self,**context):
        self.world=World(self.seed,self.level,self.variant)
        return self.observe()
    def observe(self,**context):
        return EnvironmentSnapshot(tools=SCHEMAS,state=self.world.snapshot(),metadata={'synthetic':True,'network_required':False})
    def handle_tool_call(self,tool_call,**context):
        function=tool_call.get('function') or {}
        name=tool_call.get('name') or function.get('name')
        args=tool_call.get('arguments',function.get('arguments',{}))
        if isinstance(args,str):
            try: args=json.loads(args)
            except ValueError: args=None
        if args is None: result={'ok':False,'error':'invalid_json_arguments'}
        else: result=self.world.act(name,args)
        return ToolExecutionResult(tool_call_id=tool_call.get('id') or tool_call.get('tool_call_id'),tool_name=name or 'unknown',content=json.dumps(result),result=result,success=result.get('ok',False),error=result.get('error'),state_updates=self.world.snapshot())
