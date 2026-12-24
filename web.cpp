#include <LayerShellQt/Window>
#include <QFile>
#include <QFileInfo>
#include <QDir>
#include <QGuiApplication>
#include <QQmlComponent>
#include <QQmlContext>
#include <QQuickView>
#include <QScreen>
#include <QTimer>
#include <QWebEngineSettings>
#include <QWindow>
#include <QtWebEngineQuick/qtwebenginequickglobal.h>
#include <csignal>
#include "spectrum.h"
static volatile sig_atomic_t stopping = 0;
int main(int argc, char **argv) {
  QtWebEngineQuick::initialize();
  QGuiApplication app(argc, argv);
  auto args = app.arguments();
  if (args.size() < 6)
    return 2;
  QScreen *screen = nullptr;
  for (auto s : app.screens())
    if (s->name() == args[1])
      screen = s;
  if (!screen)
    return 3;
  QQuickView view;
  auto flags = Qt::FramelessWindowHint | Qt::WindowDoesNotAcceptFocus;
  if (args.mid(6).contains("--disable-mouse"))
    flags |= Qt::WindowTransparentForInput;
  view.setFlags(flags);
  view.rootContext()->setContextProperty("protectBackground", args.mid(6).contains("--protect-background"));
  view.setScreen(screen);
  view.resize(screen->size());
  using W = LayerShellQt::Window;
  auto layer = W::get(&view);
  layer->setScreen(screen);
  layer->setScope("desktop");
  layer->setLayer(W::LayerBottom);
  layer->setExclusiveZone(-1);
  layer->setAnchors(W::Anchors(W::AnchorTop) | W::AnchorLeft | W::AnchorRight |
                    W::AnchorBottom);
  layer->setKeyboardInteractivity(W::KeyboardInteractivityNone);
  view.rootContext()->setContextProperty("wallUrl",
                                         QUrl::fromLocalFile(args[2]));
  view.rootContext()->setContextProperty("wallMuted",
                                         args.mid(6).contains("--silent"));
  view.rootContext()->setContextProperty("wallProps", args[3]);
  view.rootContext()->setContextProperty("wallFps", args[4].toInt());
  view.rootContext()->setContextProperty("wallVolume", args[5].toInt()/100.0);
  view.rootContext()->setContextProperty("primePulse", args.mid(6).contains("--prime-pulse"));
  // This project copies innerWidth into its back buffer during page startup.
  view.rootContext()->setContextProperty("waitForViewport",
      QFileInfo(args[2]).dir().dirName() == "1238478815");
  // This visualizer calls its particle listener without loading the script
  // that normally initializes the 32-element array. Its presets share the URL.
  view.rootContext()->setContextProperty("needsParticleBuffer",
      QFileInfo(args[2]).dir().dirName() == "1271777873");
  view.setResizeMode(QQuickView::SizeRootObjectToView);
  auto component = new QQmlComponent(view.engine(), &view);
  component->setData(R"qml(
import QtQuick
import QtWebEngine
WebEngineView {

 id: wallpaperView
 audioMuted: wallMuted
 Timer {
   id: viewportReady
   interval: 250
   repeat: true
   onTriggered: {
     if (wallpaperView.width > 0 && wallpaperView.height > 0 && wallpaperView.visible) {
       stop()
       wallpaperView.url = wallUrl
     }
   }
 }
 Timer {
   id: pulseStart
   interval: 200
   repeat: true
   property int attempts: 0
   onTriggered: {
     if (++attempts >= 12) stop()
     parent.runJavaScript(`
       (() => {
         const canvas = document.querySelector("canvas");
         if (!canvas) return false;
         if (!window.__wePointerMoved) {
           const x = innerWidth / 2, y = innerHeight / 2;
           const node = document.elementFromPoint(x,y) || canvas;
           node.dispatchEvent(new MouseEvent("mousemove", {
             clientX:x, clientY:y, bubbles:true, view:window
           }));
         }
         return true;
       })()`, function(ready) { if (ready) pulseStart.stop() })
   }
 }
 function feed(data) {
   runJavaScript("window.__weReceived=!!window.__weAudio;window.__weAudio?.(" + data + ")")
 }
 Component.onCompleted: {
   let script = WebEngine.script()
   script.name = "wallpaper-compat"
   script.injectionPoint = WebEngineScript.DocumentCreation
   script.worldId = WebEngineScript.MainWorld
   script.sourceCode = `
     (() => {
     if (${primePulse}) addEventListener("mousemove", e => {
       if (e.isTrusted) window.__wePointerMoved = true;
     }, true);
     const volume = ${wallVolume};
     document.addEventListener("play", e => {
       if (e.target instanceof HTMLMediaElement) e.target.volume = volume;
     }, true);
     window.wallpaperRegisterAudioListener = fn => {
       if (typeof fn !== 'function') return;
       if (${needsParticleBuffer} && typeof window.audioArrayPar === 'undefined')
         window.audioArrayPar = Array(32).fill(0);
       window.__weAudio = fn;
       setTimeout(() => {
         if (window.__weAudio === fn && !window.__weReceived) fn(Array(128).fill(0));
       }, 100);
     };
     // File origins reject history URLs used by local single-page apps.
     for (const method of ['replaceState','pushState']) {
       const original = history[method].bind(history);
       history[method] = (state,title,url) => {
         try { return original(state,title,url); }
         catch(e) {
           if(e.name !== 'SecurityError' || location.protocol !== 'file:' ||
              new URL(url, location.href).protocol !== 'file:') throw e;
           return original(state,title);
         }
       };
     }
     })();`
   userScripts.insert(script)
   if (protectBackground) {
     // Use a separate script so subframes inherit only the drag guard.
     let guard = WebEngine.script()
     guard.name = "wallpaper-background"
     guard.injectionPoint = WebEngineScript.DocumentCreation
     guard.worldId = WebEngineScript.MainWorld
     guard.runsOnSubFrames = true
     guard.sourceCode = `
       (() => {
         const controls = 'input,textarea,select,button,[contenteditable],[draggable="true"],[role="slider"]';
         const block = event => {
           const target = event.target instanceof Element ? event.target : event.target?.parentElement;
           if (target && !target.closest(controls)) event.preventDefault();
         };
         document.addEventListener('selectstart', block, true);
         document.addEventListener('dragstart', block, true);
       })();`
     userScripts.insert(guard)
   }
   if (waitForViewport) viewportReady.start()
   else url = wallUrl
 }
 settings.localContentCanAccessRemoteUrls: false
 settings.javascriptCanOpenWindows: false
 settings.playbackRequiresUserGesture: false
 onNavigationRequested: function(request) {
   if (!request.url.toString().startsWith("file:") && request.url.toString() !== "about:blank") request.action = WebEngineNavigationRequest.IgnoreRequest
 }
 onJavaScriptConsoleMessage: function(level,message,line,source) {
   if (level === 2) console.error("Wallpaper script error",line,message.substring(0,160))
 }
 onLoadingChanged: function(info) {
   if(info.status === WebEngineView.LoadSucceededStatus){
     if (primePulse) pulseStart.restart()
     runJavaScript("window.wallpaperPropertyListener?.applyGeneralProperties?.({fps:{value:"+wallFps+"}}); window.wallpaperPropertyListener?.applyUserProperties?.("+wallProps+");document.images.length",function(n){console.log("Loaded wallpaper, image elements",n)})
   } else if(info.status === WebEngineView.LoadFailedStatus) console.error(info.errorString)
 }
}
)qml",
                     QUrl("qrc:/wall.qml"));
  if (component->isError()) {
    qWarning() << component->errors();
    return 5;
  }
  view.setContent(component->url(), component, component->create());
  if (!view.rootObject()) return 6;
  if (args.mid(6).contains("--monitor-output")) new Spectrum(view.rootObject());
  view.show();
  if (qEnvironmentVariableIsSet("WE_TEST_FRAMES")) {
    for (int i : {2500, 4000})
      QTimer::singleShot(i, [&, i] {
        view.grabWindow().save(qEnvironmentVariable("WE_TEST_FRAMES") +
                               QString("-%1.png").arg(i));
      });
    QTimer::singleShot(4600, &app, &QGuiApplication::quit);
  }
  std::signal(SIGTERM, [](int) { stopping = 1; });
  QTimer timer;
  QObject::connect(&timer, &QTimer::timeout, [&] {
    if (stopping)
      app.quit();
  });
  timer.start(150);
  return app.exec();
}
