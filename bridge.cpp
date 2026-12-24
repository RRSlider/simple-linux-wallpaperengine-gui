#include <LayerShellQt/Window>
#include <QElapsedTimer>
#include <QGuiApplication>
#include <QMouseEvent>
#include <QPainter>
#include <QRasterWindow>
#include <QScreen>
#include <QTimer>
#include <QWheelEvent>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/XShm.h>
#include <X11/extensions/XTest.h>
#include <csignal>
#include <sys/shm.h>
static volatile sig_atomic_t stopNow = 0;
class Background : public QRasterWindow {
public:
  Display *d;
  ::Window picked = 0;
  QImage image;
  QElapsedTimer raised;

  XImage *shared = nullptr;
  XShmSegmentInfo segment{};
  bool tried = false;
  bool interactive = false;
  int ox = 0, oy = 0;
  void pointer(QPointF pt) {
    if (!interactive || !picked || image.isNull())
      return;
    int x = qBound(0, int(pt.x() * image.width() / width()), image.width() - 1);
    int y =
        qBound(0, int(pt.y() * image.height() / height()), image.height() - 1);
    XTestFakeMotionEvent(d, DefaultScreen(d), ox + x, oy + y, 0);
    XFlush(d);
  }
  void mouseMoveEvent(QMouseEvent *e) override { pointer(e->position()); }
  void button(QMouseEvent *e, bool pressed) {
    if (!interactive || !picked)
      return;
    pointer(e->position());
    int n = e->button() == Qt::LeftButton     ? 1
            : e->button() == Qt::MiddleButton ? 2
            : e->button() == Qt::RightButton  ? 3
                                              : 0;
    if (n)
      XTestFakeButtonEvent(d, n, pressed, 0);
    XFlush(d);
  }
  void mousePressEvent(QMouseEvent *e) override { button(e, true); }
  void mouseReleaseEvent(QMouseEvent *e) override { button(e, false); }
  void mouseDoubleClickEvent(QMouseEvent *e) override { button(e, true); }
  void wheelEvent(QWheelEvent *e) override {
    if (!interactive || !picked || !e->angleDelta().y())
      return;
    pointer(e->position());
    int n = e->angleDelta().y() > 0 ? 4 : 5;
    XTestFakeButtonEvent(d, n, True, 0);
    XTestFakeButtonEvent(d, n, False, 0);
    XFlush(d);
  }
  void releaseBuffer() {
    if (!shared)
      return;
    image = QImage();
    XShmDetach(d, &segment);
    XSync(d, False);
    shmdt(segment.shmaddr);
    shared->data = nullptr;
    XDestroyImage(shared);
    shared = nullptr;
  }
  ~Background() override { releaseBuffer(); }
  void allocate(const XWindowAttributes &a) {
    tried = true;
    if (!XShmQueryExtension(d))
      return;
    auto x = XShmCreateImage(d, a.visual, a.depth, ZPixmap, nullptr, &segment,
                             a.width, a.height);
    if (!x)
      return;
    segment.shmid =
        shmget(IPC_PRIVATE, x->bytes_per_line * x->height, IPC_CREAT | 0600);
    if (segment.shmid < 0) {
      XDestroyImage(x);
      return;
    }
    segment.shmaddr = (char *)shmat(segment.shmid, nullptr, 0);
    if (segment.shmaddr == (char *)-1) {
      shmctl(segment.shmid, IPC_RMID, nullptr);
      XDestroyImage(x);
      return;
    }
    x->data = segment.shmaddr;
    segment.readOnly = False;
    XShmAttach(d, &segment);
    XSync(d, False);
    shmctl(segment.shmid, IPC_RMID, nullptr);
    shared = x;
    qInfo() << "Wallpaper surface" << a.width << a.height;
  }
  void refresh() {
    if (!picked) {
      ::Window root, parent, *children = nullptr;
      unsigned int count = 0;
      if (!XQueryTree(d, DefaultRootWindow(d), &root, &parent, &children,
                      &count))
        return;
      for (unsigned i = 0; i < count; i++) {
        char *name = nullptr;
        if (XFetchName(d, children[i], &name) && name) {
          if (!strcmp(name, "WE-Playback"))
            picked = children[i];
          XFree(name);
        }
      }
      if (children)
        XFree(children);
      if (!picked)
        return;
    }
    XWindowAttributes attr{};
    if (!XGetWindowAttributes(d, picked, &attr) ||
        attr.map_state != IsViewable) {
      picked = 0;
      return;
    }
    if (attr.width < 100 || attr.height < 100)
      return;
    // A settings window may cover the playback surface on the private X server.
    // Occluded pixels cannot be read reliably with XGetImage.
    if (!raised.isValid() || raised.elapsed() >= 500) {
      XRaiseWindow(d, picked);
      raised.start();
    }
    ox = attr.x;
    oy = attr.y;
    if (shared &&
        (shared->width != attr.width || shared->height != attr.height)) {
      releaseBuffer();
      tried = false;
    }
    if (!tried)
      allocate(attr);
    if (shared && !XShmGetImage(d, picked, shared, 0, 0, AllPlanes))
      releaseBuffer();
    auto x = shared ? shared
                    : XGetImage(d, picked, 0, 0, attr.width, attr.height,
                                AllPlanes, ZPixmap);
    if (!x)
      return;
    if (x->bits_per_pixel == 32) {
      image = QImage((uchar *)x->data, x->width, x->height, x->bytes_per_line,
                     QImage::Format_RGB32);
      if (!shared)
        image = image.copy();
      if (!isVisible())
        show();
      update();
    }
    if (!shared)
      XDestroyImage(x);
  }
  void paintEvent(QPaintEvent *) override {
    QPainter p(this);
    p.drawImage(QRect(0, 0, width(), height()), image);
  }
};
int main(int argc, char **argv) {
  QGuiApplication app(argc, argv);
  if (argc < 3)
    return 2;
  QScreen *monitor = nullptr;
  for (auto s : app.screens())
    if (s->name() == argv[1])
      monitor = s;
  if (!monitor)
    return 3;
  if (QString(argv[2]) == "--size") {
    QSize size = monitor->size() * monitor->devicePixelRatio();
    printf("%d %d\n", size.width(), size.height());
    return 0;
  }
  if (argc != 5)
    return 2;
  Background view;
  view.d = XOpenDisplay(argv[2]);
  if (!view.d)
    return 4;
  XSetErrorHandler([](Display *, XErrorEvent *) { return 0; });
  view.interactive = QString(argv[4]) == "mouse";
  auto flags = Qt::FramelessWindowHint | Qt::WindowDoesNotAcceptFocus;
  if (!view.interactive)
    flags |= Qt::WindowTransparentForInput;
  view.setFlags(flags);
  view.setScreen(monitor);
  view.resize(monitor->size());
  using W = LayerShellQt::Window;
  auto layer = W::get(&view);
  layer->setScreen(monitor);
  layer->setScope("desktop");
  layer->setLayer(W::LayerBottom);
  layer->setExclusiveZone(-1);
  layer->setAnchors(W::Anchors(W::AnchorTop) | W::AnchorLeft | W::AnchorRight |
                    W::AnchorBottom);
  layer->setKeyboardInteractivity(W::KeyboardInteractivityNone);
  std::signal(SIGTERM, [](int) { stopNow = 1; });
  QTimer t;
  QObject::connect(&t, &QTimer::timeout, [&] {
    if (stopNow)
      app.quit();
    else
      view.refresh();
  });
  t.setTimerType(Qt::PreciseTimer);
  t.start(qRound(1000.0 / qBound(1, atoi(argv[3]), 60)));
  if (qEnvironmentVariableIsSet("WE_TEST_FRAMES")) {
    QTimer::singleShot(12000, [&] {
      if (!view.image.isNull())
        view.image.save(qEnvironmentVariable("WE_TEST_FRAMES") + ".png");
    });
  }
  QTimer::singleShot(30000, [&] {
    if (!view.isVisible())
      app.exit(6);
  });
  return app.exec();
}
