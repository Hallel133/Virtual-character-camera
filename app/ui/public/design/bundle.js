/* @ds-bundle: {"format":4,"namespace":"Obs","components":[{"name":"Button"},{"name":"TextField"},{"name":"SelectField"},{"name":"Checkbox"},{"name":"Switch"},{"name":"NavBar"},{"name":"Tabs"},{"name":"Card"},{"name":"Badge"},{"name":"Alert"},{"name":"Dialog"},{"name":"ToastProvider"},{"name":"Spinner"},{"name":"Skeleton"},{"name":"EmptyState"},{"name":"ErrorState"},{"name":"AsyncView"},{"name":"ErrorBoundary"}]} */
(function () {
  'use strict';

  var React = window.React;
  var h = React.createElement;
  var useState = React.useState;
  var useEffect = React.useEffect;
  var useRef = React.useRef;
  var useLayoutEffect = React.useLayoutEffect;
  var useCallback = React.useCallback;
  var useContext = React.useContext;
  var useId = React.useId;

  /* ---------- helpers ---------- */

  function cx() {
    return Array.prototype.filter.call(arguments, Boolean).join(' ');
  }

  function useMounted() {
    var mounted = useRef(true);
    useEffect(function () {
      mounted.current = true;
      return function () { mounted.current = false; };
    }, []);
    return mounted;
  }

  /* Works as controlled (value given) or uncontrolled (defaultValue). */
  function useControllable(value, defaultValue, onChange) {
    var state = useState(defaultValue);
    var controlled = value !== undefined;
    var current = controlled ? value : state[0];
    function set(next) {
      if (!controlled) state[1](next);
      if (onChange) onChange(next);
    }
    return [current, set];
  }

  var ICONS = {
    check: 'M20 6 9 17l-5-5',
    alert: 'M12 9v4m0 4h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z',
    info: 'M12 16v-5m0-3h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z',
    close: 'M18 6 6 18M6 6l12 12',
    menu: 'M4 6h16M4 12h16M4 18h16',
    inbox: 'M22 12h-6l-2 3h-4l-2-3H2m3.5-7h13L22 12v6a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-6Z'
  };

  function Icon(props) {
    return h('svg', {
      className: 'obs-icon', viewBox: '0 0 24 24', width: props.size || 20, height: props.size || 20,
      fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round',
      strokeLinejoin: 'round', 'aria-hidden': true, focusable: 'false'
    }, h('path', { d: ICONS[props.name] }));
  }

  function Spinner(props) {
    var label = props.label === undefined ? 'Loading' : props.label;
    return h('span', { className: 'obs-spinner-wrap', role: label ? 'status' : undefined },
      h('span', { className: cx('obs-spinner', props.size === 'lg' && 'obs-spinner-lg'), 'aria-hidden': true }),
      label ? h('span', { className: 'obs-sr' }, label) : null);
  }

  /* ---------- Button ---------- */

  /* If onClick returns a promise the button shows a spinner and ignores
     further presses until it settles. Errors go to onError. */
  function Button(props) {
    var variant = props.variant || 'secondary';
    var size = props.size || 'md';
    var loading = props.loading, disabled = props.disabled, block = props.block;
    var icon = props.icon, onClick = props.onClick, onError = props.onError;
    var rest = Object.assign({}, props);
    ['variant', 'size', 'loading', 'disabled', 'block', 'icon', 'onClick', 'onError', 'children', 'className', 'type']
      .forEach(function (key) { delete rest[key]; });

    var pendingState = useState(false);
    var lock = useRef(false);
    var mounted = useMounted();
    var busy = Boolean(loading || pendingState[0]);

    function fail(error) {
      if (onError) onError(error);
      else if (window.console) console.error(error);
    }

    function done() {
      lock.current = false;
      if (mounted.current) pendingState[1](false);
    }

    function handleClick(event) {
      if (busy || lock.current) { event.preventDefault(); return; }
      if (!onClick) return;
      var result;
      try { result = onClick(event); } catch (error) { fail(error); return; }
      if (result && typeof result.then === 'function') {
        lock.current = true;
        pendingState[1](true);
        result.then(done, function (error) { done(); fail(error); });
      }
    }

    return h('button', Object.assign(rest, {
      type: props.type || 'button',
      className: cx('obs-btn', 'obs-btn-' + variant, 'obs-btn-' + size, block && 'obs-btn-block', busy && 'is-busy', props.className),
      disabled: disabled,
      'aria-busy': busy || undefined,
      'aria-disabled': busy || undefined,
      onClick: handleClick
    }),
      h('span', { className: 'obs-btn-content' }, icon ? h(Icon, { name: icon, size: 18 }) : null, props.children),
      busy ? h('span', { className: 'obs-btn-spinner' }, h(Spinner, { label: '' })) : null);
  }

  /* ---------- Form fields ---------- */

  function Field(props) {
    var auto = useId();
    var id = props.id || auto;
    var hintId = props.hint ? id + '-hint' : null;
    var errorId = props.error ? id + '-error' : null;
    var control = {
      id: id,
      'aria-describedby': cx(hintId, errorId) || undefined,
      'aria-invalid': props.error ? true : undefined,
      required: props.required
    };
    return h('div', { className: cx('obs-field', props.error && 'has-error') },
      h('label', { className: 'obs-label', htmlFor: id }, props.label,
        props.required ? h('span', { className: 'obs-required' }, ' (required)') : null),
      props.render(control),
      props.hint ? h('p', { className: 'obs-hint', id: hintId }, props.hint) : null,
      props.error ? h('p', { className: 'obs-error-text', id: errorId }, h(Icon, { name: 'alert', size: 16 }), props.error) : null);
  }

  function splitField(props) {
    var rest = Object.assign({}, props);
    ['label', 'hint', 'error', 'required', 'id', 'multiline', 'options', 'placeholderOption', 'className']
      .forEach(function (key) { delete rest[key]; });
    return rest;
  }

  var TextField = React.forwardRef(function TextField(props, ref) {
    return h(Field, {
      id: props.id, label: props.label, hint: props.hint, error: props.error, required: props.required,
      render: function (control) {
        var tag = props.multiline ? 'textarea' : 'input';
        return h(tag, Object.assign(splitField(props), control, {
          ref: ref,
          className: cx('obs-input', props.multiline && 'obs-textarea', props.className)
        }));
      }
    });
  });

  function SelectField(props) {
    var options = Array.isArray(props.options) ? props.options : [];
    return h(Field, {
      id: props.id, label: props.label, hint: props.hint, error: props.error, required: props.required,
      render: function (control) {
        return h('select', Object.assign(splitField(props), control, { className: cx('obs-input', props.className) }),
          props.placeholderOption ? h('option', { value: '' }, props.placeholderOption) : null,
          options.map(function (o) { return h('option', { key: o.value, value: o.value }, o.label); }));
      }
    });
  }

  function ChoiceText(props) {
    return h('span', { className: 'obs-choice-text' },
      h('span', { id: props.labelId }, props.label),
      props.hint ? h('span', { className: 'obs-hint', id: props.hintId }, props.hint) : null);
  }

  function Checkbox(props) {
    var state = useControllable(props.checked, Boolean(props.defaultChecked), props.onChange);
    var id = useId();
    return h('label', { className: cx('obs-choice', props.disabled && 'is-disabled') },
      h('input', {
        type: 'checkbox', className: 'obs-checkbox', checked: state[0], disabled: props.disabled, name: props.name,
        'aria-labelledby': id + '-label', 'aria-describedby': props.hint ? id + '-hint' : undefined,
        onChange: function (e) { state[1](e.target.checked); }
      }),
      h(ChoiceText, { label: props.label, hint: props.hint, labelId: id + '-label', hintId: id + '-hint' }));
  }

  function Switch(props) {
    var state = useControllable(props.checked, Boolean(props.defaultChecked), props.onChange);
    var id = useId();
    return h('button', {
      type: 'button', role: 'switch', className: 'obs-switch', disabled: props.disabled,
      'aria-checked': state[0], 'aria-labelledby': id + '-label',
      'aria-describedby': props.hint ? id + '-hint' : undefined,
      onClick: function () { state[1](!state[0]); }
    },
      h(ChoiceText, { label: props.label, hint: props.hint, labelId: id + '-label', hintId: id + '-hint' }),
      h('span', { className: 'obs-switch-track', 'aria-hidden': true }, h('span', { className: 'obs-switch-thumb' })));
  }

  /* ---------- Navigation ---------- */

  function NavBar(props) {
    var items = Array.isArray(props.items) ? props.items : [];
    var openState = useState(false);
    var open = openState[0], setOpen = openState[1];
    var toggle = useRef(null);
    var menuId = useId();

    function onKeyDown(e) {
      if (e.key === 'Escape' && open) {
        setOpen(false);
        if (toggle.current) toggle.current.focus();
      }
    }

    return h('header', { className: 'obs-nav', onKeyDown: onKeyDown },
      h('div', { className: 'obs-nav-bar' },
        h('span', { className: 'obs-nav-brand' }, props.brand),
        h('nav', { id: menuId, className: cx('obs-nav-links', open && 'is-open'), 'aria-label': props.label || 'Main' },
          items.map(function (item) {
            return h('button', {
              key: item.id, type: 'button', className: 'obs-nav-link',
              'aria-current': item.id === props.current ? 'page' : undefined,
              onClick: function () {
                setOpen(false);
                if (props.onNavigate) props.onNavigate(item.id);
              }
            }, item.label);
          })),
        props.actions ? h('div', { className: 'obs-nav-actions' }, props.actions) : null,
        h('button', {
          ref: toggle, type: 'button', className: 'obs-iconbtn obs-nav-toggle',
          'aria-expanded': open, 'aria-controls': menuId, 'aria-label': open ? 'Close menu' : 'Open menu',
          onClick: function () { setOpen(!open); }
        }, h(Icon, { name: open ? 'close' : 'menu', size: 22 }))));
  }

  function Tabs(props) {
    var items = Array.isArray(props.items) ? props.items : [];
    var enabled = items.filter(function (i) { return !i.disabled; });
    var state = useControllable(props.value, props.defaultValue, props.onChange);
    var base = useId();
    var refs = useRef({});
    var active = enabled.filter(function (i) { return i.id === state[0]; })[0] || enabled[0];
    if (!active) return null;

    function onKeyDown(e) {
      var rtl = getComputedStyle(e.currentTarget).direction === 'rtl';
      var index = enabled.indexOf(active);
      var next = null;
      if (e.key === (rtl ? 'ArrowLeft' : 'ArrowRight')) next = (index + 1) % enabled.length;
      else if (e.key === (rtl ? 'ArrowRight' : 'ArrowLeft')) next = (index - 1 + enabled.length) % enabled.length;
      else if (e.key === 'Home') next = 0;
      else if (e.key === 'End') next = enabled.length - 1;
      if (next === null) return;
      e.preventDefault();
      state[1](enabled[next].id);
      var el = refs.current[enabled[next].id];
      if (el) el.focus();
    }

    return h('div', { className: 'obs-tabs' },
      h('div', { className: 'obs-tablist', role: 'tablist', 'aria-label': props.label, onKeyDown: onKeyDown },
        items.map(function (item) {
          var selected = item.id === active.id;
          return h('button', {
            key: item.id, type: 'button', role: 'tab', id: base + 'tab-' + item.id,
            ref: function (el) { refs.current[item.id] = el; },
            className: 'obs-tab', disabled: item.disabled, tabIndex: selected ? 0 : -1,
            'aria-selected': selected, 'aria-controls': selected ? base + 'panel' : undefined,
            onClick: function () { state[1](item.id); }
          }, item.label);
        })),
      h('div', { className: 'obs-tabpanel', role: 'tabpanel', id: base + 'panel', 'aria-labelledby': base + 'tab-' + active.id, tabIndex: 0 },
        active.content));
  }

  /* ---------- Content and feedback ---------- */

  function Card(props) {
    return h(props.as || 'section', { className: cx('obs-card', props.className) },
      props.title || props.actions ? h('div', { className: 'obs-card-head' },
        props.title ? h('h3', { className: 'obs-card-title' }, props.title) : h('span'),
        props.actions ? h('div', { className: 'obs-card-actions' }, props.actions) : null) : null,
      props.children);
  }

  function Badge(props) {
    return h('span', { className: cx('obs-badge', 'obs-tone-' + (props.tone || 'neutral')) }, props.children);
  }

  var TONE_ICON = { info: 'info', success: 'check', warning: 'alert', danger: 'alert' };

  function Alert(props) {
    var tone = TONE_ICON[props.tone] ? props.tone : 'info';
    return h('div', { className: cx('obs-alert', 'obs-tone-' + tone), role: tone === 'danger' ? 'alert' : 'status' },
      h(Icon, { name: TONE_ICON[tone] }),
      h('div', { className: 'obs-alert-body' },
        props.title ? h('strong', null, props.title) : null,
        props.children ? h('div', null, props.children) : null,
        props.action || null),
      props.onDismiss ? h('button', { type: 'button', className: 'obs-iconbtn', 'aria-label': 'Dismiss', onClick: props.onDismiss },
        h(Icon, { name: 'close', size: 18 })) : null);
  }

  /* Built on the native <dialog>: focus is trapped and restored by the browser. */
  function Dialog(props) {
    var ref = useRef(null);
    var titleId = useId();
    var dismissible = props.dismissible !== false;
    var open = Boolean(props.open);
    var latest = useRef(props);
    latest.current = props;

    function show(el) {
      if (el.open) return;
      if (typeof el.showModal === 'function') el.showModal();
      else el.setAttribute('open', '');
    }

    useEffect(function () {
      var el = ref.current;
      if (!el) return;
      if (open) {
        show(el);
        /* React's autoFocus runs before the dialog is shown, so focus here. */
        var first = el.querySelector('[data-autofocus]');
        if (first) first.focus();
      } else if (el.open) {
        if (typeof el.close === 'function') el.close();
        else el.removeAttribute('open');
      }
    }, [open]);

    /* Close before removal too, so the browser can hand focus back. */
    useLayoutEffect(function () {
      var el = ref.current;
      return function () { if (el && el.open && el.close) el.close(); };
    }, []);

    function requestClose() {
      if (latest.current.dismissible !== false && latest.current.onClose) latest.current.onClose();
    }

    return h('dialog', {
      ref: ref, className: 'obs-dialog', 'aria-labelledby': titleId,
      onCancel: function (e) { e.preventDefault(); requestClose(); },
      /* Browsers may close on a repeated Escape without a cancel event. */
      onClose: function () {
        var el = ref.current;
        if (!latest.current.open || !el || el.open) return;
        if (latest.current.dismissible === false) show(el);
        else requestClose();
      },
      onMouseDown: function (e) { if (e.target === ref.current) requestClose(); }
    },
      open ? h('div', { className: 'obs-dialog-body' },
        h('div', { className: 'obs-dialog-head' },
          h('h2', { className: 'obs-dialog-title', id: titleId }, props.title),
          dismissible ? h('button', { type: 'button', className: 'obs-iconbtn', 'aria-label': 'Close', onClick: requestClose },
            h(Icon, { name: 'close' })) : null),
        props.children,
        props.actions ? h('div', { className: 'obs-dialog-actions' }, props.actions) : null) : null);
  }

  var ToastContext = React.createContext(null);

  function ToastItem(props) {
    var toast = props.toast;
    var pausedState = useState(false);
    var paused = pausedState[0], setPaused = pausedState[1];
    var dismiss = props.onDismiss;
    var duration = toast.duration === undefined ? (toast.action ? 8000 : 5000) : toast.duration;

    useEffect(function () {
      if (paused || !duration) return undefined;
      var timer = setTimeout(function () { dismiss(toast.id); }, duration);
      return function () { clearTimeout(timer); };
    }, [paused, duration, toast.id, dismiss]);

    return h('div', {
      className: cx('obs-toast', 'obs-tone-' + (toast.tone || 'info')),
      onMouseEnter: function () { setPaused(true); },
      onMouseLeave: function () { setPaused(false); },
      onFocus: function () { setPaused(true); },
      onBlur: function () { setPaused(false); }
    },
      h(Icon, { name: TONE_ICON[toast.tone] || 'info' }),
      h('span', { className: 'obs-toast-text' }, toast.title),
      toast.action ? h(Button, {
        variant: 'ghost',
        onClick: function () { dismiss(toast.id); return toast.action.onClick(); }
      }, toast.action.label) : null,
      h('button', { type: 'button', className: 'obs-iconbtn', 'aria-label': 'Dismiss notification', onClick: function () { dismiss(toast.id); } },
        h(Icon, { name: 'close', size: 18 })));
  }

  function ToastProvider(props) {
    var state = useState([]);
    var toasts = state[0], setToasts = state[1];
    var nextId = useRef(0);

    var dismiss = useCallback(function (id) {
      setToasts(function (list) { return list.filter(function (t) { return t.id !== id; }); });
    }, []);

    var push = useCallback(function (toast) {
      var id = ++nextId.current;
      /* At most three, so notifications never cover the page. */
      setToasts(function (list) { return list.slice(-2).concat(Object.assign({}, toast, { id: id })); });
      return id;
    }, []);

    return h(ToastContext.Provider, { value: push },
      props.children,
      h('div', { className: 'obs-toasts', role: 'status', 'aria-live': 'polite' },
        toasts.map(function (t) { return h(ToastItem, { key: t.id, toast: t, onDismiss: dismiss }); })));
  }

  function missingProvider(toast) {
    if (window.console) console.warn('useToast needs a <ToastProvider>. Dropped: ' + (toast && toast.title));
  }

  function useToast() {
    return useContext(ToastContext) || missingProvider;
  }

  /* ---------- Loading, empty and error states ---------- */

  function Skeleton(props) {
    var lines = props.lines || 3;
    var rows = [];
    for (var i = 0; i < lines; i++) rows.push(h('span', { key: i, className: 'obs-skeleton-line' }));
    return h('div', { className: 'obs-skeleton', role: 'status' },
      h('span', { className: 'obs-sr' }, props.label || 'Loading'), rows);
  }

  function StateBlock(props) {
    return h('div', { className: cx('obs-state', props.tone && 'obs-state-' + props.tone), role: props.role },
      h('span', { className: 'obs-state-icon' }, h(Icon, { name: props.icon, size: 28 })),
      h('h3', { className: 'obs-state-title' }, props.title),
      props.message ? h('p', { className: 'obs-state-message' }, props.message) : null,
      props.action || null);
  }

  function EmptyState(props) {
    return h(StateBlock, {
      icon: props.icon || 'inbox', title: props.title || 'Nothing here yet',
      message: props.message, action: props.action
    });
  }

  function ErrorState(props) {
    return h(StateBlock, {
      icon: 'alert', tone: 'danger', role: 'alert',
      title: props.title || 'Something went wrong',
      message: props.message || 'Check your connection and try again.',
      action: props.onRetry ? h(Button, { variant: 'primary', onClick: props.onRetry }, props.retryLabel || 'Try again') : null
    });
  }

  /* One place that decides between loading, error, empty and ready. */
  function AsyncView(props) {
    if (props.status === 'loading') return props.loading || h(Skeleton, { lines: 4 });
    if (props.status === 'error') {
      return h(ErrorState, { title: props.errorTitle, message: props.errorMessage, onRetry: props.onRetry });
    }
    if (props.isEmpty) {
      return h(EmptyState, { title: props.emptyTitle, message: props.emptyMessage, action: props.emptyAction });
    }
    return typeof props.children === 'function' ? props.children() : props.children || null;
  }

  /* Runs an async loader. Late answers from older runs are ignored. */
  function useAsync(loader) {
    var state = useState({ status: 'loading', data: undefined, error: undefined });
    var setState = state[1];
    var run = useRef(0);
    var loaderRef = useRef(loader);
    loaderRef.current = loader;

    var reload = useCallback(function () {
      var mine = ++run.current;
      setState(function (s) { return { status: 'loading', data: s.data, error: undefined }; });
      new Promise(function (resolve) { resolve(loaderRef.current()); }).then(
        function (data) { if (mine === run.current) setState({ status: 'ready', data: data, error: undefined }); },
        function (error) { if (mine === run.current) setState({ status: 'error', data: undefined, error: error }); });
    }, []);

    useEffect(function () {
      reload();
      return function () { run.current++; };
    }, [reload]);

    function setData(next) {
      setState(function (s) {
        return { status: 'ready', data: typeof next === 'function' ? next(s.data) : next, error: undefined };
      });
    }

    return { status: state[0].status, data: state[0].data, error: state[0].error, reload: reload, setData: setData };
  }

  /* Catches render errors so one broken part cannot blank the whole page.
     It does not catch errors in event handlers; Button's onError does. */
  class ErrorBoundary extends React.Component {
    constructor(props) {
      super(props);
      this.state = { failed: false };
      this.reset = this.reset.bind(this);
    }

    static getDerivedStateFromError() {
      return { failed: true };
    }

    componentDidCatch(error, info) {
      if (this.props.onError) this.props.onError(error, info);
    }

    componentDidUpdate(previous) {
      if (this.state.failed && previous.resetKey !== this.props.resetKey) this.reset();
    }

    reset() {
      this.setState({ failed: false });
    }

    render() {
      if (!this.state.failed) return this.props.children || null;
      return h(ErrorState, {
        title: this.props.title || 'This section could not be shown',
        message: this.props.message || 'The rest of the page still works.',
        onRetry: this.reset
      });
    }
  }

  window.Obs = {
    Button: Button, TextField: TextField, SelectField: SelectField, Checkbox: Checkbox, Switch: Switch,
    NavBar: NavBar, Tabs: Tabs, Card: Card, Badge: Badge, Alert: Alert, Dialog: Dialog,
    ToastProvider: ToastProvider, useToast: useToast, Spinner: Spinner, Skeleton: Skeleton,
    EmptyState: EmptyState, ErrorState: ErrorState, AsyncView: AsyncView, useAsync: useAsync,
    ErrorBoundary: ErrorBoundary, Icon: Icon
  };
})();
