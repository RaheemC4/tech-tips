from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from tool_windows import WindowLink, FloatingTools, ToolSurface, inset_rect
from tool_dialogs import Dialog, ToolDialogs, fit_dialog

class DialogLayoutTests(unittest.TestCase):
    def test_keeps_position_or_centres_new_prompt(self):
        frame=(-1100,200,-300,800)
        self.assertEqual(fit_dialog(frame,(-1050,240,-650,540)),(-1050,240,400,300))
        self.assertEqual(fit_dialog(frame,(10,20,410,320)),(-900,350,400,300))
        self.assertEqual(fit_dialog(frame,(10,20,410,320),(700,-30)),(-700,200,400,300))

    def test_shrinks_resizable_windows_but_preserves_fixed_dialog_buttons(self):
        frame=(100,200,700,650)
        self.assertEqual(fit_dialog(frame,(0,0,900,550),resizable=True),(100,200,600,450))
        self.assertEqual(fit_dialog(frame,(0,0,900,550)),(-50,200,900,550))

class Native:
    def __init__(self):
        self.bounds={1:(100,100,1300,900),2:(128,190,1272,872)}
        self.writes=[]
    def GetWindowRect(self,hwnd,out):
        out._obj.left,out._obj.top,out._obj.right,out._obj.bottom=self.bounds[hwnd];return 1
    def GetDpiForWindow(self,hwnd): return 96
    def IsIconic(self,hwnd): return False
    def IsZoomed(self,hwnd): return False
    def SetWindowPos(self,hwnd,after,x,y,w,h,flags):
        old=self.bounds[hwnd]
        if flags&1: w,h=old[2]-old[0],old[3]-old[1]
        self.bounds[hwnd]=(x,y,x+w,y+h);self.writes.append(hwnd)
    def move(self,hwnd,dx,dy):
        a,b,c,d=self.bounds[hwnd];self.bounds[hwnd]=(a+dx,b+dy,c+dx,d+dy)

class MovementTests(unittest.TestCase):
    def test_owned_dialog_refits_after_dpi_change_without_repeated_writes(self):
        for wizard in (True, False):
            u = Native()
            u.GetWindowThreadProcessId = Mock(return_value=1)
            u.GetClassNameW = Mock()
            u.IsWindowVisible = Mock(return_value=True)
            u.GetWindowLongPtrW = lambda h, field: 2 if field == -8 else 0x40000
            u.bounds[3] = (1600, 10, 2100, 610)
            u.GetDpiForWindow = lambda h: 144 if u.writes else 96
            link = WindowLink(u, 1, 2, surface=Mock(key='treesize', crop=(0,0,0)))
            dialogs = ToolDialogs(link, lambda h: True)
            dialogs.items[3] = Dialog((0,1), False, False, side_wizard=wizard)
            original = u.SetWindowPos
            def resize(hwnd, after, x, y, w, h, flags):
                self.assertEqual(bool(flags & 0x0400), wizard)
                original(hwnd, after, x, y, w, h if u.writes else 900, flags)
            u.SetWindowPos = resize
            dialogs.follow()
            dialogs.follow()
            self.assertEqual(u.writes, [3,3])
            self.assertEqual(u.bounds[3][1::2], (190,872))

    def test_publisher_drag_moves_both_windows_then_repairs_unsolicited_moves(self):
        for key in ('driverbooster', 'treesize'):
            u = Native()
            u.GetWindowLongPtrW = Mock(return_value=1)
            link = WindowLink(u, 1, 2, surface=Mock(key=key, geometry=inset_rect))
            u.move(2, 330, 90)
            link.pending_events = [(0x000A, 2), (0x800B, 2)]
            link.process_events()
            link.reconcile()
            self.assertEqual(u.writes, [1], 'Never write back to the window being dragged')
            self.assertEqual(u.bounds[1][:2], (430, 190))
            link.pending_events = [(0x000B, 2)]
            link.process_events()
            u.move(2, -28, 70)
            link.reconcile()
            self.assertEqual(u.bounds[1][:2], (430, 190))
            self.assertEqual(u.bounds[2][:2], (458, 280))

    def test_dpi_change_must_not_scale_the_new_physical_bounds_twice(self):
        u = Native()
        link = WindowLink(u, 1, 2, surface=Mock(key='openmouse', geometry=inset_rect))
        u.GetDpiForWindow = lambda hwnd: 144 if hwnd == 2 and not u.writes else 96
        original = u.SetWindowPos
        def dpi_change(hwnd, *args):
            original(hwnd, *args)
            if len(u.writes) == 1:
                u.bounds[2] = (-1892, -180, -856, 555)
        u.bounds[1] = (-1920, -270, -310, 950)
        with patch.object(u, 'SetWindowPos', side_effect=dpi_change):
            link.changed(1)
            link.changed(2)
        self.assertEqual(u.bounds[2], (-1892, -180, -338, 922))
        self.assertEqual(u.writes, [2, 2])

    def test_next_host_move_during_foreign_window_resize_is_not_consumed(self):
        u = Native()
        link = WindowLink(u, 1, 2)
        original = u.SetWindowPos
        def move_again(hwnd, *args):
            original(hwnd, *args)
            u.move(1, 13, 7)
        u.move(1, 13, 7)
        with patch.object(u, 'SetWindowPos', side_effect=move_again):
            link.changed(1)
        link.changed(1)
        self.assertEqual(u.bounds[2], (154, 204, 1298, 886))

    def test_custom_capture_only_drags_from_caption_and_ends_on_release(self):
        u = Native()
        def cursor(point):
            point._obj.x, point._obj.y = 220, y
            return True
        u.GetCursorPos = cursor
        link = WindowLink(u, 1, 2, surface=Mock(key='driverbooster', geometry=inset_rect))
        for y, expected in [(250, 100), (210, 112)]:
            u.move(2, 12, 0)
            link.pending_events = [(8, 2), (0x800B, 2), (9, 2)]
            link.process_events()
            self.assertEqual(u.bounds[1][0], expected)
            self.assertIsNone(link.dragging)
            self.assertEqual(u.bounds[2][0], expected + 28)

    def test_layout_callback_defers_native_resize_until_callback_returns(self):
        u=Native()
        u.SetWinEventHook=Mock(return_value=1)
        u.UnhookWinEvent=Mock()
        link=WindowLink(u,1,2)
        link.start()
        u.writes.clear()
        u.move(1,100,50)
        link.callback(1,0x800B,1,0,0,0,0)
        self.assertEqual(u.writes,[], 'Native resize re-entered the notification')
        link.process_events()
        self.assertEqual(u.writes,[2])
        self.assertEqual(u.bounds[2][:2],(228,240))
        link.close()

    def test_chrome_repair_preserves_windows_minimized_state(self):
        u=Mock();u.GetWindowLongPtrW.return_value=0x20CF0000
        surface=ToolSurface.__new__(ToolSurface)
        surface.user=u;surface.hwnd=22;surface.key='bcu';surface.strip=0x21CF0000
        with patch('tool_windows.chrome_insets',return_value=(1,0,1)):
            self.assertTrue(surface.ensure_chrome())
        u.SetWindowLongPtrW.assert_called_once_with(22,-16,0x20000000)

    def test_tool_drags_move_host_without_writing_back_or_feedback(self):
        u=Native();link=WindowLink(u,1,2);link.dragging=2
        for _ in range(100):
            u.move(2,3,-2);link.changed(2)
            link.changed(1);link.changed(2) # queued notifications of our own work
            self.assertEqual(u.bounds[2][0]-u.bounds[1][0],28)
            self.assertEqual(u.bounds[2][1]-u.bounds[1][1],90)
        self.assertEqual(u.writes,[1]*100)
    def test_next_drag_arriving_during_host_move_is_not_consumed(self):
        u=Native();link=WindowLink(u,1,2);link.dragging=2
        original=u.SetWindowPos
        def move_and_deliver_next(hwnd,*args):
            original(hwnd,*args)
            if hwnd==1: u.move(2,13,7)
        u.move(2,13,7)
        with patch.object(u,'SetWindowPos',side_effect=move_and_deliver_next):
            link.changed(2)
        link.changed(2)
        self.assertEqual(u.bounds[1],(126,114,1326,914))
        self.assertEqual(u.bounds[2],(154,204,1298,886))
        self.assertEqual(u.writes,[1,1])

    def test_host_drags_move_tool_without_feedback(self):
        u=Native();link=WindowLink(u,1,2)
        for _ in range(100):
            u.move(1,-2,3);link.changed(1);link.changed(2);link.changed(1)
        self.assertEqual(u.writes,[2]*100)
    def test_hidden_tools_do_not_move_host(self):
        u=Native();link=WindowLink(u,1,2,lambda:False)
        u.move(2,100,100);link.changed(2);self.assertEqual(u.writes,[])
    def test_programmatic_tool_movement_does_not_move_host(self):
        u=Native();link=WindowLink(u,1,2)
        before=u.bounds[1];u.move(2,-32000,-32000);link.changed(2)
        self.assertEqual(u.bounds[1],before)
        self.assertEqual(u.writes,[2])
    def test_close_requests_only_tool_and_never_terminates_process(self):
        floating=FloatingTools();floating.windows={'fixture':(22,11)}
        u=Mock();u.IsWindow.return_value=True;u.IsIconic.return_value=False;u.GetWindowLongPtrW.return_value=11;u.PostMessageW.return_value=1
        floating._native=lambda:u;floating.focus=Mock(return_value=True)
        order=[]
        floating.hide=Mock(side_effect=lambda key:order.append('hide'))
        floating.on_return_focus=lambda:order.append('return focus')
        with patch('tool_windows.handoff_focus',return_value=True) as transfer:
            self.assertTrue(floating.close_tool('fixture')['ok'])
            transfer.assert_called_once_with(u,11,22)
        u.PostMessageW.assert_called_once_with(22,0x10,0,0)
        floating.focus.assert_not_called()
        self.assertEqual(order,['hide','return focus'])
        u.ShowWindow.assert_not_called()

    def test_shutdown_waits_for_tool_that_vetoes_close(self):
        floating=FloatingTools();floating.windows={'fixture':(22,11)};floating.active={'fixture'}
        floating.close_tool=Mock(return_value={'ok':True})
        floating.has_open_windows=Mock(return_value=True)
        self.assertFalse(floating.shutdown(timeout=0))
        floating.close_tool.assert_called_once_with('fixture')
        self.assertFalse(floating.stop.is_set())


class StartupSelectionTests(unittest.TestCase):
    def test_input_sites_and_dialogs_are_not_suppressed(self):
        from tool_startup import should_suppress
        for key in ('dlss','nvpi','bcu','openmouse'):
            self.assertFalse(should_suppress(key,'',0x80000000,0,100000,True))
            self.assertFalse(should_suppress(key,'Confirm action',0x00CF0000,0,200000,True))
        self.assertTrue(should_suppress('dlss','DLSS Swapper',0,0,100000,False))
        self.assertTrue(should_suppress('openmouse','OpenMouse Desktop',0,0,100000,False))
        self.assertFalse(should_suppress('openmouse','OpenMouse Desktop Setup',0,0,100000,False))
        self.assertTrue(should_suppress('bcu','',0x80000000,0x80000,100000,True))
