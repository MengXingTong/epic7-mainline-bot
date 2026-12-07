"""No OS input. Default GUI worker must not navigate to account settings."""
import tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from PIL import Image
from assistant_config import atomic_json,load_settings,read_json
from assistant_worker import prepare_selected_profile,run_request

class DirectStartTests(unittest.TestCase):
    def test_mainline_dispatches_without_profile_and_same_request_cannot_restart(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d);root=home/'old-client';root.mkdir()
            state=root/'state.json';state.write_bytes(b'old history remains private and untouched')
            folder=home/'runs'/'test';folder.mkdir(parents=True)
            request=dict(settings=dict(task='mainline',observe=False,data_dir=str(root)),
                         target=dict(client='mumu',serial='127.0.0.1:16384',package='example.game'),
                         user_selected_profile=True,run_dir=str(folder),run_id='test')
            with patch('assistant_instances.exclusive_target'),patch('assistant_worker.prepare_selected_profile') as prepare, \
                 patch('assistant_worker.validate_run') as validate,patch('assistant_worker.mainline_run') as run:
                run_request(request)
                status=read_json(folder/'status.json')
                run_request(request)
            run.assert_called_once()
            prepare.assert_not_called();validate.assert_not_called()
            self.assertEqual(read_json(folder/'status.json'),status)
            self.assertEqual(state.read_bytes(),b'old history remains private and untouched')
            self.assertFalse((folder/'state.json').exists())

    def test_portable_gui_can_open_with_unavailable_legacy_progress(self):
        with tempfile.TemporaryDirectory() as d,patch('assistant_portable.enabled',return_value=True):
            home=Path(d);missing=home/'missing'
            atomic_json(home/'profile.json',{'data_dir':str(missing)})
            atomic_json(home/'settings.json',{'data_dir':str(missing),'task':'mainline'})
            self.assertEqual(load_settings(home,require_profile=False)['task'],'mainline')
            with self.assertRaisesRegex(ValueError,'进度丢失'):load_settings(home)
            self.assertFalse(missing.exists())

    def test_existing_profile_is_read_in_place_without_account_ocr(self):
        root=Path('existing-profile');state={'attempted':{},'completed':{}}
        with patch('assistant_instances.known_target_root',return_value=None),patch('assistant_config.history_gate',return_value=(root,state)),patch('pc_quickstart.inspect_account',side_effect=AssertionError('No account OCR')):
            self.assertEqual(prepare_selected_profile({'settings':{'data_dir':str(root)},'target':{'client':'pc','hwnd':10,'pid':20,'created':30}},Mock()),root)
    def test_first_start_verifies_lobby_only_and_never_opens_settings(self):
        with tempfile.TemporaryDirectory() as d:
            home=Path(d).resolve();root=home/'profile'
            transport=Mock();transport.capture.return_value=SimpleNamespace(image=Image.new('RGB',(800,450)))
            ocr=Mock(return_value=([],None));ctl=Mock()
            request={'settings':{},'target':{'client':'pc','hwnd':10,'pid':20,'created':30},'user_selected_profile':True,'run_dir':d,'run_id':'test'}
            with patch('assistant_config.HOME',home),patch('assistant_portable.registered_root',return_value=None),patch('assistant_portable.initialize_selected',return_value=(root,{})) as initialize,patch('assistant_transport.UnifiedTransport',return_value=transport),patch('rapidocr_onnxruntime.RapidOCR',return_value=ocr),patch('runner.classify',return_value='lobby'),patch('pc_quickstart.inspect_account',side_effect=AssertionError('No account navigation')):
                result=prepare_selected_profile(request,ctl)
            self.assertEqual(result,root);initialize.assert_called_once_with(True,home)
            self.assertEqual([c[0] for c in transport.method_calls],['capture','ensure'])
    def test_unknown_first_frame_does_not_initialize_or_click(self):
        with tempfile.TemporaryDirectory() as d:
            transport=Mock();transport.capture.return_value=SimpleNamespace(image=Image.new('RGB',(800,450)))
            request={'settings':{},'target':{'client':'pc','hwnd':10,'pid':20,'created':30},'user_selected_profile':True,'run_dir':d,'run_id':'test'}
            with patch('assistant_config.HOME',Path(d)),patch('assistant_portable.registered_root',return_value=None),patch('assistant_portable.initialize_selected') as initialize,patch('assistant_transport.UnifiedTransport',return_value=transport),patch('rapidocr_onnxruntime.RapidOCR',return_value=Mock(return_value=([],None))),patch('runner.classify',return_value='unknown'):
                with self.assertRaises(RuntimeError):prepare_selected_profile(request,Mock())
            initialize.assert_not_called();transport.tap.assert_not_called()
    def test_foreground_mode_is_rejected_before_any_native_api(self):
        from assistant_transport import UnifiedTransport
        from pc_backend import PcSafetyError
        with patch('pc_backend.Win32Api',side_effect=AssertionError('Foreground must never initialize')):
            with self.assertRaises(PcSafetyError):UnifiedTransport({'pc_input':'foreground'},{'client':'pc'})
