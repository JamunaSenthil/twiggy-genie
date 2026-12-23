import React from "react";
import {
  CUISINE_FALLBACK_PHOTOS,
  DISH_IMAGE_MANIFEST,
  FOOD_FALLBACK_PHOTO,
  RESTAURANT_IMAGE_MANIFEST,
} from "./foodImageManifest";

export const CUISINE_PHOTOS: Record<string, string> = {
  "South Indian": "/images/food/licensed/masala-dosa.jpg",
  "North Indian": "/images/food/licensed/dal-makhani.jpg",
  Biryani: "/images/food/licensed/chicken-curry.jpg",
  Chinese: "/images/food/licensed/chinese-noodles.jpg",
  Desserts: "/images/food/licensed/rasmalai.jpg",
  Healthy: "/images/food/licensed/veg-thali.jpg",
  Seafood: "/images/food/licensed/fish-curry.jpg",
  "Street Food": "/images/food/licensed/pani-puri.jpg",
};

export const HERO_PHOTOS = {
  left: "/images/food/licensed/veg-thali.jpg",
  right: "/images/food/licensed/chicken-curry.jpg",
  delivery: "/images/food/licensed/masala-dosa.jpg",
  safe: "/images/food/licensed/idli-sambar.jpg",
  genie: "/images/food/licensed/gulab-jamun.jpg",
};

export function getCuisineFallbackPhoto(cuisine?: string): string {
  if (cuisine && CUISINE_FALLBACK_PHOTOS[cuisine]) {
    return CUISINE_FALLBACK_PHOTOS[cuisine];
  }
  return FOOD_FALLBACK_PHOTO;
}

export function getDishPhotoById(dishId: string, cuisine?: string): string {
  return DISH_IMAGE_MANIFEST[dishId] || getCuisineFallbackPhoto(cuisine);
}

export function getRestaurantPhotoById(restaurantId: string, cuisine?: string): string {
  return RESTAURANT_IMAGE_MANIFEST[restaurantId] || getCuisineFallbackPhoto(cuisine);
}

interface FoodBannerProps {
  cuisine: string;
  dishId?: string;
  dishName?: string;
  restaurantId?: string;
  aspectClass?: string;
  badge?: string;
  bottomLeftBadge?: string;
}

export const FoodBanner: React.FC<FoodBannerProps> = ({
  cuisine,
  dishId,
  dishName,
  restaurantId,
  aspectClass = "aspect-[16/10]",
  badge,
  bottomLeftBadge,
}) => {
  const fallbackSrc = getCuisineFallbackPhoto(cuisine);
  const src = dishId
    ? getDishPhotoById(dishId, cuisine)
    : restaurantId
    ? getRestaurantPhotoById(restaurantId, cuisine)
    : CUISINE_PHOTOS[cuisine] || fallbackSrc;

  return (
    <div className={`relative w-full ${aspectClass} overflow-hidden bg-orange-50 select-none group`}>
      <img
        src={src}
        alt={dishName || cuisine}
        loading="lazy"
        onError={(event) => {
          if (!event.currentTarget.src.endsWith(fallbackSrc)) {
            event.currentTarget.src = fallbackSrc;
          }
        }}
        className="w-full h-full object-cover object-center transition-transform duration-500 group-hover:scale-105"
      />
      <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-black/10 to-transparent pointer-events-none" />

      {badge && (
        <span className="absolute top-3 right-3 px-3 py-1 rounded-full bg-white text-[#172033] text-[12px] font-extrabold shadow">
          {badge}
        </span>
      )}

      {bottomLeftBadge && (
        <span className="absolute bottom-3 left-3 px-3 py-1 rounded-lg bg-[#172033]/85 backdrop-blur-sm text-white text-[12px] font-bold">
          {bottomLeftBadge}
        </span>
      )}
    </div>
  );
};
