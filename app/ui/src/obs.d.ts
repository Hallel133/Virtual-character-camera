import type * as React from 'react';
export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger';
export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'; size?: 'md' | 'lg'; loading?: boolean; block?: boolean;
  icon?: 'check' | 'alert' | 'info' | 'close' | 'menu' | 'inbox'; onClick?: (e: React.MouseEvent) => void | Promise<unknown>; onError?: (error: unknown) => void;
}
interface FieldProps { label: React.ReactNode; hint?: React.ReactNode; error?: React.ReactNode; required?: boolean; id?: string }
export type TextFieldProps = FieldProps & { multiline?: boolean } & React.InputHTMLAttributes<HTMLInputElement>;
export type SelectFieldProps = FieldProps & { options: { value: string; label: string }[]; placeholderOption?: string } & React.SelectHTMLAttributes<HTMLSelectElement>;
export interface CheckboxProps { label: React.ReactNode; hint?: React.ReactNode; checked?: boolean; defaultChecked?: boolean; disabled?: boolean; name?: string; onChange?: (checked: boolean) => void }
export type SwitchProps = Omit<CheckboxProps, 'name'>;
export interface NavBarProps { brand: React.ReactNode; items: { id: string; label: React.ReactNode }[]; current?: string; onNavigate?: (id: string) => void; actions?: React.ReactNode; label?: string }
export interface TabsProps { items: { id: string; label: React.ReactNode; content?: React.ReactNode; disabled?: boolean }[]; value?: string; defaultValue?: string; onChange?: (id: string) => void; label?: string }
export interface CardProps { title?: React.ReactNode; actions?: React.ReactNode; as?: string; className?: string; children?: React.ReactNode }
export interface BadgeProps { tone?: Tone; children?: React.ReactNode }
export interface AlertProps { tone?: Exclude<Tone, 'neutral'>; title?: React.ReactNode; action?: React.ReactNode; onDismiss?: () => void; children?: React.ReactNode }
export interface DialogProps { open: boolean; title: React.ReactNode; onClose?: () => void; dismissible?: boolean; actions?: React.ReactNode; children?: React.ReactNode }
export interface ToastProviderProps { children?: React.ReactNode }
export interface Toast { title: React.ReactNode; tone?: Exclude<Tone, 'neutral'>; duration?: number; action?: { label: string; onClick: () => void } }
export interface SpinnerProps { size?: 'lg'; label?: string }
export interface SkeletonProps { lines?: number; label?: string }
export interface EmptyStateProps { title?: React.ReactNode; message?: React.ReactNode; action?: React.ReactNode; icon?: string }
export interface ErrorStateProps { title?: React.ReactNode; message?: React.ReactNode; onRetry?: () => void; retryLabel?: string }
export interface AsyncViewProps {
  status: 'loading' | 'error' | 'ready'; isEmpty?: boolean; onRetry?: () => void; loading?: React.ReactNode;
  errorTitle?: string; errorMessage?: string; emptyTitle?: string; emptyMessage?: string; emptyAction?: React.ReactNode;
  children?: React.ReactNode | (() => React.ReactNode);
}
export interface ErrorBoundaryProps { resetKey?: unknown; title?: string; message?: string; onError?: (error: Error, info: React.ErrorInfo) => void; children?: React.ReactNode }
export declare function useToast(): (toast: Toast) => number | void;
export declare function useAsync<T>(loader: () => T | Promise<T>): { status: 'loading' | 'error' | 'ready'; data?: T; error?: unknown; reload: () => void; setData: (next: T | ((prev: T) => T)) => void };
export declare const Button: React.ComponentType<ButtonProps>;
export declare const TextField: React.ComponentType<TextFieldProps>;
export declare const SelectField: React.ComponentType<SelectFieldProps>;
export declare const Checkbox: React.ComponentType<CheckboxProps>;
export declare const Switch: React.ComponentType<SwitchProps>;
export declare const NavBar: React.ComponentType<NavBarProps>;
export declare const Tabs: React.ComponentType<TabsProps>;
export declare const Card: React.ComponentType<CardProps>;
export declare const Badge: React.ComponentType<BadgeProps>;
export declare const Alert: React.ComponentType<AlertProps>;
export declare const Dialog: React.ComponentType<DialogProps>;
export declare const ToastProvider: React.ComponentType<ToastProviderProps>;
export declare const Spinner: React.ComponentType<SpinnerProps>;
export declare const Skeleton: React.ComponentType<SkeletonProps>;
export declare const EmptyState: React.ComponentType<EmptyStateProps>;
export declare const ErrorState: React.ComponentType<ErrorStateProps>;
export declare const AsyncView: React.ComponentType<AsyncViewProps>;
export declare const ErrorBoundary: React.ComponentType<ErrorBoundaryProps>;
