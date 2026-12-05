"""Apply the optional live indices exclusively during composite playback."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import ast

def patch(module):
    for fn in module.body:
        if not isinstance(fn,ast.FunctionDef):continue
        if fn.name=='dispatch':
            fn.body[0:0]=ast.parse("global _composite_query\n_composite_query=operation=='generate'").body
        elif fn.name=='constrain_projection_lesson':
            change_constraints(fn)
        elif fn.name=='validate_workflow':
            # This function needs a hash map for lookup and stable order only for probes.
            for n in ast.walk(fn):
                if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='elems':
                    n.value=expr("{e['id']:e for e in doc['scene']['elements']}")
                if isinstance(n,ast.Call) and ast.unparse(n)=='list(elems.values())':
                    n.func=ast.Name('list',ast.Load())
                    n.args=[expr("doc['scene']['elements']")]
    return module

def expr(s):
    return ast.parse(s,mode='eval').body

def change_constraints(fn):
    for i,n in enumerate(fn.body):
        if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='available':
            fn.body[i+1:i+1]=ast.parse("if _composite_query:\n available=GeometryIndex(by_id,available,aliases.values())\n _miter_limits=MiterLimits()").body
            break
    nested={n.name:n for n in fn.body if isinstance(n,ast.FunctionDef)}
    finite=nested['finite_candidates']
    finite.args.args.extend(ast.arg(k) for k in ('point','axis','value'))
    finite.args.defaults.extend(ast.Constant(None) for _ in range(3))
    loop=next(n for n in finite.body if isinstance(n,ast.For))
    assert ast.unparse(loop.iter)=='sorted(available)'
    loop.iter=expr("available.candidates(actual,point,axis,value) if _composite_query else sorted(available)")
    for fn_name,attrs in [('known_point',['xy']),('witness',['None','axis','value'])]:
        query=next(n for n in ast.walk(nested[fn_name]) if isinstance(n,ast.Call) and ast.unparse(n.func)=='finite_candidates')
        query.args.extend(expr(a) for a in attrs)
    miter=nested['miter']
    first=next(i for i,n in enumerate(miter.body) if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='positions')
    end=next(i for i,n in enumerate(miter.body) if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='points')
    opt=ast.parse("if _composite_query:\n low,high=_miter_limits.limits(elements,inverse,c,origins['left'][0])").body[0]
    opt.orelse=miter.body[first:end]
    miter.body[first:end]=[opt]
