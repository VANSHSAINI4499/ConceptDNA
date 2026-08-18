import React from "react";

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: "default" | "interactive" | "glass" | "bordered" | "elevated";
  padding?: "none" | "sm" | "md" | "lg";
}

export const Card = React.forwardRef<HTMLDivElement, CardProps>(
  ({ children, variant = "default", padding = "md", className = "", ...props }, ref) => {
    const baseClasses = "rounded-xl transition-all duration-200 overflow-hidden";

    const variantClasses = {
      default: "bg-paper-card border border-ink-60/15 text-ink shadow-xs",
      interactive:
        "bg-paper-card border border-ink-60/15 text-ink shadow-xs hover:border-helix/40 hover:shadow-md hover:-translate-y-0.5 cursor-pointer",
      glass: "bg-paper/70 backdrop-blur-md border border-ink-60/15 text-ink shadow-xs",
      bordered: "bg-transparent border border-ink-60/20 text-ink",
      elevated: "bg-paper-card border border-ink-60/10 text-ink shadow-md hover:shadow-lg",
    };

    const paddingClasses = {
      none: "p-0",
      sm: "p-4",
      md: "p-6",
      lg: "p-8",
    };

    return (
      <div
        ref={ref}
        className={`${baseClasses} ${variantClasses[variant]} ${paddingClasses[padding]} ${className}`}
        {...props}
      >
        {children}
      </div>
    );
  }
);

Card.displayName = "Card";

export type CardHeaderProps = React.HTMLAttributes<HTMLDivElement>;

export const CardHeader: React.FC<CardHeaderProps> = ({ children, className = "", ...props }) => (
  <div className={`space-y-1.5 mb-4 ${className}`} {...props}>
    {children}
  </div>
);

export interface CardTitleProps extends React.HTMLAttributes<HTMLHeadingElement> {
  as?: "h1" | "h2" | "h3" | "h4" | "h5" | "h6";
}

export const CardTitle: React.FC<CardTitleProps> = ({
  children,
  as: Component = "h3",
  className = "",
  ...props
}) => (
  <Component className={`font-serif text-lg font-semibold text-ink leading-tight ${className}`} {...props}>
    {children}
  </Component>
);

export type CardDescriptionProps = React.HTMLAttributes<HTMLParagraphElement>;

export const CardDescription: React.FC<CardDescriptionProps> = ({
  children,
  className = "",
  ...props
}) => (
  <p className={`text-xs text-ink-60 leading-normal ${className}`} {...props}>
    {children}
  </p>
);

export type CardContentProps = React.HTMLAttributes<HTMLDivElement>;

export const CardContent: React.FC<CardContentProps> = ({ children, className = "", ...props }) => (
  <div className={`${className}`} {...props}>
    {children}
  </div>
);

export type CardFooterProps = React.HTMLAttributes<HTMLDivElement>;

export const CardFooter: React.FC<CardFooterProps> = ({ children, className = "", ...props }) => (
  <div className={`mt-6 pt-4 border-t border-ink-60/10 flex items-center justify-between ${className}`} {...props}>
    {children}
  </div>
);

export default Card;
