#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

// Board coordinates in 50 um cells. F.Cu, In2.Cu and B.Cu are signal layers.
// In3.Cu is a 3V3 pour shared with higher-cost overflow routes.
constexpr int W = 1560, H = 1040, S = W * H, N = S * 4;
constexpr double widths[] = {0.10, 0.16, 0.24, 0.35, 0.45};
int x(int p) { return p % W; }
int y(int p) { return (p % S) / W; }
int cell(double a, double b, int l) {
  return l * S + lround(a * 20) + W * lround(b * 20);
}
struct Mask {
  short id = 0;
  void add(int n) { id = id && id != n ? -1 : n; }
  bool clear(int n) const { return id == 0 || id == n; }
};
Mask blocked[5][N], drill[S];
int hole[S];
bool pad[S];
int distTo[N], prevCell[N], generation[N], epoch;
void mark(int n, int l, double a, double b, double w, double h, double radius,
          bool isPad = false) {
  for (int j = max(0, int((b - h / 2 - 0.6) * 20));
       j <= min(H - 1, int((b + h / 2 + 0.6) * 20)); ++j)
    for (int i = max(0, int((a - w / 2 - 0.6) * 20));
         i <= min(W - 1, int((a + w / 2 + 0.6) * 20)); ++i) {
      double dx = max(0., abs(i * .05 - a) - w / 2),
             dy = max(0., abs(j * .05 - b) - h / 2);
      double d = sqrt(dx * dx + dy * dy) - radius;
      int p = i + j * W;
      if (d < .285)
        drill[p].add(n);
      if (isPad && d < .16)
        pad[p] = true;
      for (int k = 0; k < 5; k++)
        if (d < widths[k] / 2 + .108)
          blocked[k][p + l * S].add(n);
    }
}
void via(int n, int p) {
  int q = p % S;
  hole[q] = n;
  for (int l = 0; l < 4; l++)
    mark(n, l, x(q) * .05, y(q) * .05, 0, 0, .175);
  for (int i = -8; i <= 8; i++)
    for (int j = -8; j <= 8; j++)
      if (i * i + j * j < 64)
        drill[q + i + j * W].add(-1);
  cout << "V " << n << " " << x(q) << " " << y(q) << "\n";
}
int heuristic(int a, int b) {
  int i = abs(x(a) - x(b)), j = abs(y(a) - y(b));
  return 10 * max(i, j) + 4 * min(i, j);
}
struct Node {
  int f, c, p;
  bool operator<(const Node &o) const {
    return f > o.f || (f == o.f && c < o.c);
  }
};
bool route(int net, int src, int dst, int k, bool plane, bool outer) {
  ++epoch;
  if (!plane && !outer)
    swap(src, dst);
  priority_queue<Node> open;
  auto push = [&](int p, int from, int cost) {
    if (!blocked[k][p].clear(net))
      return;
    if (generation[p] == epoch && cost >= distTo[p])
      return;
    generation[p] = epoch;
    prevCell[p] = from;
    distTo[p] = cost;
    int h = plane ? 0
                  : (heuristic(p, dst) * 14 / 10 +
                     (p / S == dst / S || hole[dst % S] == net ? 0 : 480));
    open.push({cost + h, cost, p});
  };
  push(src, -1, 0);
  if (!outer && hole[src % S] == net)
    for (int l = 0; l < 4; l++)
      push(src % S + l * S, -1, 0);
  int end = -1, limit = plane ? 120000 : 750000;
  while (!open.empty() && --limit) {
    auto [f, c, p] = open.top();
    open.pop();
    if (c != distTo[p])
      continue;
    if (plane ? drill[p % S].clear(net) && (!pad[p % S] || c >= 220)
              : p == dst || (p % S == dst % S && hole[p % S] == net)) {
      end = p;
      break;
    }
    for (int dir : {1, -1, W, -W, W + 1, W - 1, -W + 1, -W - 1}) {
      int q = p + dir;
      if (x(q) < 42 || x(q) > W - 42 || y(q) < 42 || y(q) > H - 42)
        continue;
      int turn = prevCell[p] >= 0 && p - prevCell[p] != dir ? 22 : 0;
      int cost = c + turn + (p / S == 3 ? 13 : 0) +
                 (abs(dir) == 1 || abs(dir) == W ? 10 : 14);
      push(q, p, cost);
    }
    if (!plane && !outer && hole[p % S] == net) {
      for (int l = 0; l < 4; l++)
        push(p % S + l * S, p, c + 50);
    }
    if (!plane && !outer && drill[p % S].clear(net)) {
      int earlier = p;
      while (prevCell[earlier] >= 0 && earlier / S == prevCell[earlier] / S &&
             heuristic(p, earlier) < 140)
        earlier = prevCell[earlier];
      if (prevCell[earlier] >= 0 &&
          hypot(x(earlier) - x(p), y(earlier) - y(p)) < 9.1)
        continue;
      for (int l = 0; l < 4; l++)
        if (l != p / S)
          push(p % S + l * S, p,
               c + (l == 3 ? 1800 : 490) + (pad[p % S] ? 300 : 0));
    }
  }
  if (end < 0) {
    if (plane && drill[src % S].clear(net))
      end = src;
    else
      return false;
  }
  if (plane)
    via(net, end);
  int last = end;
  for (int p = end; p >= 0; p = prevCell[p]) {
    int q = prevCell[p];
    mark(net, p / S, x(p) * .05, y(p) * .05, 0, 0, widths[k] / 2);
    if (q < 0 || q - p != prevCell[last] - last || p / S != q / S) {
      if (last != p)
        cout << "T " << net << " " << last / S << " " << x(last) << " "
             << y(last) << " " << x(p) << " " << y(p) << " " << widths[k]
             << "\n";
      last = p;
    }
    if (q >= 0 && p / S != q / S) {
      if (hole[p % S] != net)
        via(net, p);
      last = q;
    }
  }
  return true;
}
int main() {
  char op;
  int n, l, m, k;
  double a, b, c, d;
  while (cin >> op >> n >> l >> a >> b >> m >> c >> d >> k) {
    if (op == 'P') {
      for (int i = 0; i < 4; i++)
        if (l == i || l < 0)
          mark(n, i, a, b, c, d, 0, true);
      if (l < 0)
        mark(-1, 1, a, b, c, d, .05);
    } else if (op == 'H') {
      int p = cell(a, b, 0);
      if (drill[p].clear(n))
        via(n, p);
    } else if (op == 'S') {
      int p = cell(a, b, 0);
      if (drill[p].clear(n) && !pad[p])
        via(n, p);
    } else if (op == 'V')
      via(n, cell(a, b, 0));
    else {
      bool done = false;
      for (int j = k; j >= 0 && !done; --j) {
        done = route(n, cell(a, b, l), cell(c, d, m), j, op == 'G', op == 'F');
        if (!done && !j && op == 'R')
          done = route(n, cell(c, d, m), cell(a, b, l), 0, false, false);
        if (done && j < k)
          cerr << "neck " << n << " " << a << " " << b << " " << widths[j]
               << "\n";
      }
      if (!done)
        cerr << "failed " << n << " " << a << " " << b << " " << c << " " << d
             << "\n";
    }
  }
}
