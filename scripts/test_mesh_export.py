"""Real BRep/mesh checks and HTML disclosure guards for offline 3D."""
import base64,copy,hashlib,json,math,re,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_interactive_lesson import lesson_fixture
from interactive_lesson import write_lesson,validate_model3d
from mesh_export import mesh_from_shape,attach_step_model
from step_export import export_step
import cadquery as cq

class MeshExportTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name)
  self.shape=cq.Workplane().box(30,20,10).faces('>Z').workplane().hole(6).val()
  self.path=self.folder/'part.step';export_step(self.shape,self.path,source_mode='dimensioned')
  self.lesson=attach_step_model(lesson_fixture(),self.path)
 def tearDown(self):self.tmp.cleanup()
 def test_closed_mesh_volume_and_unit_normals(self):
  m=self.lesson['model3d'];validate_model3d(m)
  vol=0
  for i in range(0,len(m['positions']),9):
   a,b,c=[m['positions'][i+j:i+j+3] for j in (0,3,6)]
   cross=[b[1]*c[2]-b[2]*c[1],b[2]*c[0]-b[0]*c[2],b[0]*c[1]-b[1]*c[0]]
   vol+=sum(x*y for x,y in zip(a,cross))/6
  self.assertGreater(vol,0)
  self.assertLess(abs(vol/self.shape.Volume()-1),.003)
  for i in range(0,len(m['normals']),3):self.assertAlmostEqual(math.hypot(*m['normals'][i:i+3]),1,places=5)
 def test_attachment_exact_bytes_and_offline_html(self):
  m=self.lesson['model3d'];self.assertEqual(base64.b64decode(m['step_attachment']['base64']),self.path.read_bytes())
  out=self.folder/'lesson.html';write_lesson(self.lesson,out)
  s=out.read_text();self.assertIn('createCadViewer',s);self.assertNotIn('__CAD_VIEWER_JS__',s)
  self.assertIsNone(re.search(r'<(?:script|link)[^>]+(?:src|href)=["\']https?://',s))
  self.assertIn("connect-src 'none'",s)
 def test_restricted_exports_remove_model_and_step_data(self):
  secret=self.lesson['model3d']['step_attachment']['base64']
  for mode in ['construction','exercise']:
   out=self.folder/(mode+'.html');write_lesson(self.lesson,out,mode)
   s=out.read_text();payload=json.loads(re.search(r'id="lesson-data">(.*?)</script>',s,re.S)[1])
   self.assertNotIn('model3d',payload);self.assertNotIn(secret,s);self.assertNotIn('const CADMath',s)
 def test_attachment_rejects_modified_bytes(self):
  m=self.lesson['model3d'];m['step_attachment']['sha256']='0'*64
  with self.assertRaisesRegex(ValueError,'identity'):validate_model3d(m)
 def test_attachment_requires_passing_report(self):
  rp=self.path.with_suffix('.step.validation.json');r=json.loads(rp.read_text());r['status']='failed';rp.write_text(json.dumps(r))
  with self.assertRaisesRegex(ValueError,'passing validation'):attach_step_model(lesson_fixture(),self.path)
 def test_invalid_mesh_rejected(self):
  m=self.lesson['model3d'];m['normals'][0:3]=[0,0,0]
  with self.assertRaisesRegex(ValueError,'normalized'):validate_model3d(m)
 def test_sphere_without_physical_edges_exports(self):
  sphere=cq.Workplane().sphere(10).val()
  path=self.folder/'sphere.step';export_step(sphere,path,source_mode='dimensioned')
  lesson=attach_step_model(lesson_fixture(),path)
  model=lesson['model3d'];self.assertEqual(model['edge_positions'],[])
  self.assertEqual(model['edge_segment_count'],0)
  validate_model3d(model)
  out=self.folder/'sphere.html';write_lesson(lesson,out)
  self.assertTrue(out.exists());self.assertIn('"edge_positions":[]',out.read_text())
 def test_q26_curve_mesh_is_outward_and_close_to_brep(self):
  from example_ear_model import build_model
  shape=build_model();m=mesh_from_shape(shape);vol=0
  for i in range(0,len(m['positions']),9):
   a,b,c=[m['positions'][i+j:i+j+3] for j in (0,3,6)]
   vol+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6
  self.assertGreater(vol,0);self.assertLess(abs(vol/shape.Volume()-1),.006)

if __name__=='__main__':unittest.main()
